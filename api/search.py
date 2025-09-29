from flask import Flask, jsonify, request
import json
import re
import os
from datetime import datetime
import boto3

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

@app.route('/api/search', methods=['GET'])
def search_recordings():
    """Search through all recordings"""
    try:
        query = request.args.get('q', '').lower()
        if not query:
            return jsonify({'error': 'Query parameter required'}), 400

        files = list_json_files_from_s3()
        results = []

        for filename in files:
            timestamp_info = parse_timestamp(filename)
            if not timestamp_info:
                continue

            # Filter by cutoff date
            if timestamp_info['datetime'] <= CUTOFF_DATE:
                continue

            data = load_json_from_s3(filename)
            if not data:
                continue

            # Search in various fields
            searchable_content = ""

            # Add response content
            if 'response' in data:
                searchable_content += str(data['response']).lower() + " "

            # Add parsed response content
            if 'parsed_response' in data:
                for key, value in data['parsed_response'].items():
                    if value:
                        searchable_content += str(value).lower() + " "

            # Add custom analysis if exists
            if 'custom_analyses' in data:
                for analysis in data['custom_analyses']:
                    if 'response' in analysis:
                        searchable_content += str(analysis['response']).lower() + " "
                    if 'parsed_response' in analysis:
                        for key, value in analysis['parsed_response'].items():
                            if value:
                                searchable_content += str(value).lower() + " "

            # Check if query matches
            if query in searchable_content:
                results.append({
                    'id': timestamp_info['timestamp'],
                    'date': timestamp_info['date'],
                    'time': timestamp_info['time'],
                    'filename': filename
                })

        # Sort by datetime descending (newest first)
        results.sort(key=lambda x: x['id'], reverse=True)

        return jsonify({
            'results': results,
            'total': len(results),
            'query': request.args.get('q', '')
        })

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