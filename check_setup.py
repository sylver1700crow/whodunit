# Setup — the final check: are the libraries, the data and the model ready?
# Run from the project folder: python check_setup.py

import gradio
import ollama
import pandas

print("Libraries: OK")

cases = pandas.read_csv("data/cases.csv", sep=";", encoding="utf-8-sig")
print("Data: OK,", len(cases), "cases")

response = ollama.chat(
    model="lfm3-omni",
    messages=[{"role": "user", "content": "Only answer: ready"}],
)
print("Model: OK,", response.message.content)
