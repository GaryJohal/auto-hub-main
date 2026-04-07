response_format = {
    "type": "json_schema",
    "name": "ticket_insight_schema",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "ticket_id": {
                "type": "number",
                "description": "Same ticket number received in the payload"
            },
            "client_ticket_id": {
                "type": ["number", "null"],
                "description": "Need to identify the client's board ticket id from the ticket details, summary or notes"
            },
            "device_name": {
                "type": ["string", "null"],
                "description": "Device name if identifiable from the ticket details"
            },
            "client_name": {
                "type": "string",
                "description": "Must exactly match the client field from ticket payload"
            },
            "sub_client": {
                "type": ["string", "null"],
                "description": "Department/location/sub-entity if identifiable"
            },
            "issue": {
                "type": "string",
                "description": "High-level category of major issue"
            },
            "sub_issue": {
                "type": "string",
                "description": "More specific technical issue"
            },
            "insights": {
                "type": "string",
                "description": "Structured paragraph explaining what happened and root cause of the issue"
            },
            "resolution": {
                "type": "string",
                "description": "Summary of Resolution provided on the ticket"
            },
            "confidence": {
                "type": "number",
                "minimum": 0.0,
                "maximum": 1.0,
                "description": "Confidence score between 0.0 and 1.0"
            }
        },
        "required": [
            "ticket_id",
            "client_ticket_id",
            "device_name",
            "client_name",
            "sub_client",
            "issue",
            "sub_issue",
            "insights",
            "confidence",
            "resolution"
        ],
        "additionalProperties": False
    }
}
