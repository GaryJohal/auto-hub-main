import os

current_working_directory = os.getcwd()

with open(f"{current_working_directory}/utils/system_prompt.txt", "r", encoding="utf-8") as file:
    content = file.read()
    system_prompt = content