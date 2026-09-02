import os
import json
import shutil

def generate_filename(data):
    """
    Organize files based on their extracted data
    """

    data = json.loads(data)
    #parse JSON string into a dictionary
    if data['purchase_order_number'] is not None:
        filename = f"{data['date']} - {data['vendor']} - {data['description']} - {data['purchase_order_number']} - {data['part_number']}.pdf"
    else:
        filename = f"{data['date']} - {data['vendor']} - {data['description']} - {data['part_number']}.pdf"
        return filename

if __name__ == "__main__":
    from extractor import extract_data
    result = extract_data("samples/sample.pdf")
    filename = generate_filename(result)
    print(filename)
