# Takes a PDF file and sends it to Claude Vision API
# Returns structured data: date, vendor, description, part number, PO, document type
import os
import base64
from anthropic import Anthropic
from dotenv import load_dotenv
from pdf2image import convert_from_path
from io import BytesIO

load_dotenv()

client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

PROMPT = """You are a document analysis assistant. You are looking at a scanned business document. Extract the following fields:

date: the document date.
vendor: the company that sold or shipped the items.
description: a SHORT human-readable label, 2-5 words max (e.g. "Zubaz Pants", NOT a full item listing with quantities, sizes and colors). If there are multiple items, pick the primary one or summarize them in 2-5 words.
part_number: ONE manufacturer or vendor part number - a numeric or alphanumeric code printed on the document (e.g. "11637"). NOT a product name. NOT a SKU invented from the product name. Never return more than one part number. If the document has no real part number, return null.
purchase_order_number: the Purchase Order number, if available.
who_ordered_it: who ordered the items, if available.
doc_type: must be exactly one of these five values: purchase_order, packing_slip, credit_card_receipt, bill_of_lading_in, bill_of_lading_out

Return only a JSON object with these exact keys:
date:
vendor:
description:
purchase_order_number:
part_number:
who_ordered_it:
doc_type:

If a field is not found return null for that field"""

def extract_data(file_path):
  """
  Extract structured data from a PDF file and send it to the Claude Vision API.
  Returns an object with keys: date, vendor, description, part number, PO, document type.
  """
  images = []

  documents = convert_from_path(file_path)
  for doc in documents:

    buffer = BytesIO()

    doc.save(buffer, format="JPEG")

    img_bytes = buffer.getvalue()

    img_base64_bytes = base64.b64encode(img_bytes)
    images.append(img_base64_bytes.decode("utf-8"))

  content = []

  for image in images:
    content.append({
      "type": "image",
      "source": {"type": "base64", "media_type": "image/jpeg", "data": image
      }
    })

  content.append({
    "type": "text",
    "text": PROMPT
  })

  response = client.messages.create(
    model="claude-haiku-4-5",
    max_tokens=1024,
    messages=[{"role": "user", "content": content}]
  )

  raw =  response.content[0].text
  cleaned = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()

  print("Cleaned response:")
  print(cleaned)
  return cleaned


