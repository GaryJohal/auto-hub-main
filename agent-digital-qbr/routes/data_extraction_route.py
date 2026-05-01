import base64
import os
import json
import re
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, UploadFile, File
from pydantic import BaseModel
import fitz  # PyMuPDF
from openai import AsyncOpenAI
import pandas as pd

router = APIRouter()

# Vision model for image analysis - requires vision capabilities
# gpt-4o is used for image/PDF analysis as it supports vision
VISION_MODEL = os.getenv("OPENAI_VISION_MODEL", "gpt-4o")

DOWNLOADS_ROOT = Path(__file__).resolve().parents[1] / "downloads" / "sharepoint"
PATCH_BREAKDOWN_KEYS = [
    "fully_patched",
    "approved_pending",
    "install_error",
    "reboot_required",
    "no_data",
    "no_policy",
]
DEFAULT_PATCH_SUMMARY_POINTS = [
    "Patch compliance data was not available.",
]
PATCH_EXTRACTION_SYSTEM_PROMPT = (
    "You analyze patch management report pages and return only structured data. "
    "Identify the patch compliance status counts shown in the report, preserve exact integers when visible, "
    "and write 2 or 3 concise bullet-ready summary lines about the patch posture. "
    "If a status is not visible, return 0 for that field. Do not add any keys outside the required schema."
)
PATCH_EXTRACTION_USER_PROMPT = (
    "Analyze these Patch Management summary report pages. Extract the exact integer counts for these statuses: "
    "Fully Patched, Approved Pending, Install Error, Reboot Required, No Data, and No Policy. "
    "Set compliant_count equal to Fully Patched. "
    "Set missing_count equal to the sum of Approved Pending, Install Error, Reboot Required, No Data, and No Policy. "
    "Also provide 2 or 3 short summary_points suitable for rendering as bullets on a slide."
)
PATCH_EXTRACTION_JSON_SCHEMA = {
    "name": "patch_compliance_extraction",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "summary": {"type": "string"},
            "summary_points": {
                "type": "array",
                "items": {"type": "string"},
            },
            "compliance_details": {"type": "string"},
            "compliant_count": {"type": "integer"},
            "missing_count": {"type": "integer"},
            "breakdown": {
                "type": "object",
                "properties": {
                    "fully_patched": {"type": "integer"},
                    "approved_pending": {"type": "integer"},
                    "install_error": {"type": "integer"},
                    "reboot_required": {"type": "integer"},
                    "no_data": {"type": "integer"},
                    "no_policy": {"type": "integer"},
                },
                "required": [
                    "fully_patched",
                    "approved_pending",
                    "install_error",
                    "reboot_required",
                    "no_data",
                    "no_policy",
                ],
                "additionalProperties": False,
            },
        },
        "required": [
            "summary",
            "summary_points",
            "compliance_details",
            "compliant_count",
            "missing_count",
            "breakdown",
        ],
        "additionalProperties": False,
    },
}

class PatchExtractionRequest(BaseModel):
    client_name: str
    year: int
    quarter: str

class BackupExtractionRequest(BaseModel):
    client_name: str
    year: int
    quarter: str


def _normalize_patch_result(result_data: dict[str, Any]) -> dict[str, Any]:
    breakdown = result_data.get("breakdown") if isinstance(result_data.get("breakdown"), dict) else {}
    normalized_breakdown: dict[str, int] = {}

    for key in PATCH_BREAKDOWN_KEYS:
        normalized_breakdown[key] = int(float(breakdown.get(key) or 0))

    compliant_count = normalized_breakdown["fully_patched"]
    missing_count = sum(
        value for key, value in normalized_breakdown.items()
        if key != "fully_patched"
    )

    if compliant_count <= 0:
        compliant_count = int(float(result_data.get("compliant_count") or 0))
        normalized_breakdown["fully_patched"] = compliant_count

    if missing_count <= 0:
        missing_count = int(float(result_data.get("missing_count") or 0))
        if missing_count > 0 and sum(normalized_breakdown.values()) == compliant_count:
            normalized_breakdown["approved_pending"] = missing_count

    details = (
        f"Fully Patched: {normalized_breakdown['fully_patched']}, "
        f"Approved Pending: {normalized_breakdown['approved_pending']}, "
        f"Install Error: {normalized_breakdown['install_error']}, "
        f"Reboot Required: {normalized_breakdown['reboot_required']}, "
        f"No Data: {normalized_breakdown['no_data']}, "
        f"No Policy: {normalized_breakdown['no_policy']}"
    )

    result_data["breakdown"] = normalized_breakdown
    result_data["compliant_count"] = compliant_count
    result_data["missing_count"] = missing_count
    result_data["total_devices"] = compliant_count + missing_count
    result_data["compliance_details"] = str(result_data.get("compliance_details") or details)
    result_data["summary"] = str(result_data.get("summary") or "Patch compliance data was not available.")
    raw_summary_points = result_data.get("summary_points")
    if isinstance(raw_summary_points, list):
        summary_points = [str(item).strip() for item in raw_summary_points if str(item).strip()]
    else:
        summary_points = []
    if not summary_points:
        summary_text = result_data["summary"]
        summary_points = [segment.strip() for segment in re.split(r"(?<=[.!?])\s+", summary_text) if segment.strip()]
    if not summary_points:
        summary_points = DEFAULT_PATCH_SUMMARY_POINTS[:]
    result_data["summary_points"] = summary_points[:3]
    return result_data

async def do_extract_patch_management(pdf_path: Path) -> dict:
    if not pdf_path.exists():
        raise ValueError("Patch Management PDF not found")
        
    client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    if not client.api_key:
        raise ValueError("OPENAI_API_KEY is not set in environment.")

    try:
        doc = fitz.open(pdf_path)
        base64_images = []
        
        # Convert first 3 pages (where charts usually are) to images
        for page_num in range(min(3, len(doc))):
            page = doc.load_page(page_num)
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2)) # bump resolution
            img_bytes = pix.tobytes("png")
            base64_images.append(base64.b64encode(img_bytes).decode('utf-8'))
            
        doc.close()
    except Exception as e:
        raise ValueError(f"Failed to process PDF: {str(e)}")

    messages = [
        {
            "role": "system",
            "content": PATCH_EXTRACTION_SYSTEM_PROMPT,
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": PATCH_EXTRACTION_USER_PROMPT,
                }
            ],
        },
    ]
    
    for b64_img in base64_images:
        messages[1]["content"].append({
            "type": "image_url",
            "image_url": {
                "url": f"data:image/png;base64,{b64_img}",
                "detail": "high"
            }
        })
        
    try:
        response = await client.chat.completions.create(
            model=VISION_MODEL,  # Requires vision capabilities for image analysis
            messages=messages,
            response_format={
                "type": "json_schema",
                "json_schema": PATCH_EXTRACTION_JSON_SCHEMA,
            },
            max_tokens=500
        )
        
        result_content = response.choices[0].message.content
        if result_content:
             result_data = json.loads(result_content)
        else:
             result_data = {}

        return _normalize_patch_result(result_data)
    except Exception as e:
        raise ValueError(f"OpenAI API error: {str(e)}")


async def do_extract_backup_report(excel_path: Path) -> dict:
    if not excel_path.exists():
        raise ValueError("Backup Report XLSX not found")
        
    try:
        # Read the excel file
        df = pd.read_excel(excel_path)
        total_rows = len(df)
        
        # The known metadata columns from the report format
        metadata_cols = ['Company', 'Device Type', 'Device Name', 'Job Name', 'Backup Software']
        # Any column not in metadata is considered a date column with statuses
        date_cols = [col for col in df.columns if str(col).strip() not in metadata_cols and not str(col).startswith('Unnamed')]
        
        insights = {
            "total_items_analyzed": total_rows,
            "summary": "Backup data analyzed successfully."
        }
        
        if date_cols:
            success_count = 0
            total_checks = 0
            company_rows: list[dict[str, int | str]] = []

            def _normalize_status_cells(series: pd.Series) -> pd.Series:
                return series.astype(str).str.strip()

            def _filter_countable_cells(series: pd.Series) -> pd.Series:
                normalized = _normalize_status_cells(series)
                return normalized[~normalized.str.lower().isin(['nan', 'nat', 'none', ''])]

            def _count_success_failed(series: pd.Series) -> tuple[int, int]:
                countable = _filter_countable_cells(series)
                success_total = int(countable.str.lower().eq("success").sum())
                failed_total = int(countable.str.lower().eq("failed").sum())
                return success_total, failed_total
            
            for col in date_cols:
                column_success, column_failed = _count_success_failed(df[col])
                success_count += column_success
                total_checks += column_success + column_failed
                
            success_rate = (success_count / total_checks * 100) if total_checks > 0 else 0
            insights["success_rate"] = f"{success_rate:.1f}"
            insights["successful_backups"] = success_count
            insights["failed_backups"] = total_checks - success_count

            if "Company" in df.columns:
                company_series = (
                    df["Company"]
                    .fillna("")
                    .astype(str)
                    .str.strip()
                    .replace("", pd.NA)
                    .ffill()
                    .fillna("")
                )
                valid_company_mask = company_series.ne("")
                if valid_company_mask.any():
                    company_names = company_series[valid_company_mask].drop_duplicates().tolist()
                    for company_name in company_names:
                        company_mask = company_series.eq(company_name)
                        company_success = 0
                        company_failed = 0
                        for col in date_cols:
                            row_success, row_failed = _count_success_failed(df.loc[company_mask, col])
                            company_success += row_success
                            company_failed += row_failed

                        if company_success > 0 or company_failed > 0:
                            company_rows.append(
                                {
                                    "company_name": company_name,
                                    "success": company_success,
                                    "failed": company_failed,
                                }
                            )

            insights["company_rows"] = company_rows
            
            if success_rate > 95:
                insights["summary"] = f"Excellent backup health with a {success_rate:.1f}% success rate across {total_checks} daily checks."
            elif success_rate > 85:
                insights["summary"] = f"Good backup health ({success_rate:.1f}% success). Some minor failures require attention."
            else:
                insights["summary"] = f"Critical backup issues detected. Success rate is only {success_rate:.1f}%. Immediate action required."
        else:
            insights["summary"] = "Data extracted, but no date/status columns found for success rate calculation."
            insights["company_rows"] = []

        # Extract some additional metrics if available
        numeric_cols = df.select_dtypes(include=['number']).columns
        if len(numeric_cols) > 0:
            insights["metrics"] = {}
            for col in numeric_cols:
                if 'id' not in col.lower() and 'size' in col.lower(): 
                   insights["metrics"][col] = f"{df[col].sum():.2f}"

        return insights
        
    except Exception as e:
        raise ValueError(f"Failed to process Excel report: {str(e)}")

def _find_latest_file(directory: Path, ext: str) -> Path | None:
    """Return the most recently modified file in *directory* with the given extension."""
    if not directory.exists():
        return None
    matches = [
        f for f in directory.iterdir()
        if f.is_file() and f.suffix.lower() == ext.lower()
    ]
    if not matches:
        return None
    return max(matches, key=lambda f: f.stat().st_mtime)


@router.post("/extract/patch-management")
async def extract_patch_management(body: PatchExtractionRequest):
    request_dir = DOWNLOADS_ROOT / body.client_name / f"{body.year}-{body.quarter.lower()}"
    pdf_path = _find_latest_file(request_dir, ".pdf")
    if pdf_path is None:
        raise HTTPException(
            status_code=404,
            detail=f"No PDF file found in '{request_dir}'. "
                   "Download the report from SharePoint first.",
        )

    try:
        result_data = await do_extract_patch_management(pdf_path)
        return {
            "status": "success",
            "file_used": pdf_path.name,
            "data": result_data,
        }
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/extract/backup-report")
async def extract_backup_report(body: BackupExtractionRequest):
    request_dir = DOWNLOADS_ROOT / body.client_name / f"{body.year}-{body.quarter.lower()}"
    excel_path = _find_latest_file(request_dir, ".xlsx")
    if excel_path is None:
        raise HTTPException(
            status_code=404,
            detail=f"No XLSX file found in '{request_dir}'. "
                   "Download the report from SharePoint first.",
        )

    try:
        insights = await do_extract_backup_report(excel_path)
        return {
            "status": "success",
            "file_used": excel_path.name,
            "data": insights,
        }
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/extract/patch-compliance-upload")
async def extract_patch_compliance_upload(file: UploadFile = File(...)):
    """Accept a direct PDF upload, extract patch compliance data via AI, and return it."""
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted for patch compliance reports.")

    contents = await file.read()
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(contents)
        tmp_name = tmp.name

    tmp_path = Path(tmp_name)
    try:
        result_data = await do_extract_patch_management(tmp_path)
        return {"status": "success", "file_used": file.filename, "data": result_data}
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        tmp_path.unlink(missing_ok=True)


@router.post("/extract/backup-report-upload")
async def extract_backup_report_upload(file: UploadFile = File(...)):
    """Accept a direct Excel upload, extract backup health data, and return it."""
    fname = file.filename or ""
    if not fname.lower().endswith((".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="Only Excel files (.xlsx, .xls) are accepted for backup reports.")

    suffix = ".xlsx" if fname.lower().endswith(".xlsx") else ".xls"
    contents = await file.read()
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(contents)
        tmp_name = tmp.name

    tmp_path = Path(tmp_name)
    try:
        insights = await do_extract_backup_report(tmp_path)
        return {"status": "success", "file_used": file.filename, "data": insights}
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        tmp_path.unlink(missing_ok=True)
