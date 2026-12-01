FROM python:3.12-slim
RUN apt-get update && apt-get install -y tesseract-ocr tesseract-ocr-por \
 libgl1 libglib2.0-0
RUN pip install torch torchvision \
 --index-url https://download.pytorch.org/whl/cpu
RUN pip install ultralytics pytesseract fastapi uvicorn python-multipart
WORKDIR /app
RUN python -c "from ultralytics import YOLO; YOLO('yolov8n.pt')"
COPY app/ .
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]