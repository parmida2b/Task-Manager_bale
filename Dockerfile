# Use a lightweight Python base image
FROM python:3.11-slim

# Set the working directory
WORKDIR /app

# Copy the requirements file
COPY requirements.txt .

# Install dependencies (using --no-cache-dir is crucial for size)
RUN pip install --no-cache-dir \
    --index-url https://mirror2.chabokan.net/pypi/simple/ \
    -r requirements.txt

# Copy the font file and project code
COPY . .

# Set the command to run the bot
CMD ["python", "bot_polling.py"]
