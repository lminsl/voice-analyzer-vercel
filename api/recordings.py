from flask import Flask, jsonify, request
import json
import re
import os
from datetime import datetime
import boto3
from botocore.exceptions import NoCredentialsError

app = Flask(__name__)

# Configuration
CUTOFF_DATE = datetime(2025, 9, 3)

def parse_timestamp(filename):
    """Extract timestamp from filename like '20250905142532.json'"""
    match = re.match(r'(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})\.json$', filename)
    if match:
        year, month, day, hour, minute, second = match.groups()
        return {
            'timestamp': filename.replace('.json', ''),
            'date': f"{year}-{month}-{day}",
            'time': f"{hour}:{minute}:{second}",
            'datetime': datetime(int(year), int(month), int(day), int(hour), int(minute), int(second))
        }
    return None

def get_s3_client():
    """Get S3 client with credentials from environment variables"""
    return boto3.client('s3',
        aws_access_key_id=os.environ.get('AWS_ACCESS_KEY_ID'),
        aws_secret_access_key=os.environ.get('AWS_SECRET_ACCESS_KEY'),
        region_name=os.environ.get('AWS_REGION', 'us-east-1')
    )

def list_json_files_from_s3():
    """List JSON files from S3 bucket"""
    try:
        s3_client = get_s3_client()
        bucket_name = os.environ.get('S3_BUCKET_NAME')

        response = s3_client.list_objects_v2(
            Bucket=bucket_name,
            Prefix='output/json/'
        )

        files = []
        if 'Contents' in response:
            for obj in response['Contents']:
                key = obj['Key']
                filename = os.path.basename(key)
                if filename.endswith('.json'):
                    files.append(filename)

        return files
    except Exception as e:
        print(f"Error listing S3 files: {e}")
        return []

def load_json_from_s3(filename):
    """Load JSON file from S3"""
    try:
        s3_client = get_s3_client()
        bucket_name = os.environ.get('S3_BUCKET_NAME')

        response = s3_client.get_object(
            Bucket=bucket_name,
            Key=f'output/json/{filename}'
        )

        content = response['Body'].read().decode('utf-8')
        return json.loads(content)
    except Exception as e:
        print(f"Error loading {filename} from S3: {e}")
        return None

@app.route('/api/recordings', methods=['GET'])
def get_recordings():
    """Get all recordings with basic metadata"""
    try:
        files = list_json_files_from_s3()
        recordings = []

        for filename in files:
            timestamp_info = parse_timestamp(filename)
            if not timestamp_info:
                continue

            # Filter by cutoff date
            if timestamp_info['datetime'] <= CUTOFF_DATE:
                continue

            recordings.append({
                'id': timestamp_info['timestamp'],
                'date': timestamp_info['date'],
                'time': timestamp_info['time'],
                'filename': filename
            })

        # Sort by datetime descending (newest first)
        recordings.sort(key=lambda x: x['id'], reverse=True)

        return jsonify({
            'recordings': recordings,
            'total': len(recordings)
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/recordings/<recording_id>', methods=['GET'])
def get_recording_details(recording_id):
    """Get detailed information for a specific recording"""
    try:
        filename = f"{recording_id}.json"
        data = load_json_from_s3(filename)

        if not data:
            return jsonify({'error': 'Recording not found'}), 404

        return jsonify(data)

    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Vercel serverless function handler
def handler(request):
    with app.test_request_context(request.url, method=request.method, headers=request.headers, data=request.get_data()):
        try:
            response = app.dispatch_request()
            return response
        except Exception as e:
            return jsonify({'error': str(e)}), 500