from flask import Flask, jsonify, request
import json
import os
import re
from datetime import datetime, timedelta
import boto3

app = Flask(__name__)

# Configuration
CUTOFF_DATE = datetime(2025, 9, 3)

def get_s3_client():
    """Get S3 client with credentials from environment variables"""
    return boto3.client('s3',
        aws_access_key_id=os.environ.get('AWS_ACCESS_KEY_ID'),
        aws_secret_access_key=os.environ.get('AWS_SECRET_ACCESS_KEY'),
        region_name=os.environ.get('AWS_REGION', 'us-east-1')
    )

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

def parse_timestamp_from_audio_filename(filename):
    """Extract timestamp from audio filename like '20250905 173654-*.m4a'"""
    match = re.match(r'(\d{4})(\d{2})(\d{2}) (\d{2})(\d{2})(\d{2})', filename)
    if match:
        year, month, day, hour, minute, second = match.groups()
        return {
            'timestamp': f"{year}{month}{day}{hour}{minute}{second}",
            'date': f"{year}-{month}-{day}",
            'time': f"{hour}:{minute}:{second}",
            'datetime': datetime(int(year), int(month), int(day), int(hour), int(minute), int(second))
        }
    return None

def list_audio_files_from_s3():
    """List audio files from S3 bucket"""
    try:
        s3_client = get_s3_client()
        bucket_name = os.environ.get('S3_BUCKET_NAME')

        response = s3_client.list_objects_v2(
            Bucket=bucket_name,
            Prefix='data/'
        )

        files = []
        if 'Contents' in response:
            for obj in response['Contents']:
                key = obj['Key']
                filename = os.path.basename(key)
                if filename.lower().endswith('.m4a') and filename.startswith('20'):
                    files.append({
                        'filename': filename,
                        'size': obj['Size'],
                        'last_modified': obj['LastModified']
                    })

        return files
    except Exception as e:
        print(f"Error listing S3 audio files: {e}")
        return []

def list_processed_files_from_s3():
    """List processed JSON files from S3 bucket"""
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
                    files.append({
                        'filename': filename,
                        'size': obj['Size'],
                        'last_modified': obj['LastModified']
                    })

        return files
    except Exception as e:
        print(f"Error listing S3 processed files: {e}")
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

@app.route('/api/status/overview', methods=['GET'])
def get_processing_overview():
    """Get an overview of processing status"""
    try:
        # Get all audio files
        audio_files = list_audio_files_from_s3()

        # Get all processed files
        processed_files = list_processed_files_from_s3()
        processed_timestamps = set()

        for processed_file in processed_files:
            timestamp_info = parse_timestamp(processed_file['filename'])
            if timestamp_info:
                processed_timestamps.add(timestamp_info['timestamp'])

        # Analyze audio files
        total_audio_files = 0
        processable_files = 0
        processed_files_count = 0
        unprocessed_files = []
        recent_files = []
        total_size = 0

        cutoff_datetime = CUTOFF_DATE

        for audio_file in audio_files:
            filename = audio_file['filename']
            timestamp_info = parse_timestamp_from_audio_filename(filename)

            if not timestamp_info:
                continue

            total_audio_files += 1
            total_size += audio_file['size']

            # Check if after cutoff date
            if timestamp_info['datetime'] > cutoff_datetime:
                processable_files += 1

                # Check if processed
                if timestamp_info['timestamp'] in processed_timestamps:
                    processed_files_count += 1
                else:
                    unprocessed_files.append({
                        'filename': filename,
                        'timestamp': timestamp_info['timestamp'],
                        'date': timestamp_info['date'],
                        'time': timestamp_info['time'],
                        'size': audio_file['size']
                    })

                # Check if recent (last 7 days)
                if timestamp_info['datetime'] > datetime.now() - timedelta(days=7):
                    recent_files.append({
                        'filename': filename,
                        'timestamp': timestamp_info['timestamp'],
                        'date': timestamp_info['date'],
                        'time': timestamp_info['time'],
                        'processed': timestamp_info['timestamp'] in processed_timestamps
                    })

        # Sort lists
        unprocessed_files.sort(key=lambda x: x['timestamp'], reverse=True)
        recent_files.sort(key=lambda x: x['timestamp'], reverse=True)

        return jsonify({
            'summary': {
                'total_audio_files': total_audio_files,
                'processable_files': processable_files,
                'processed_files': processed_files_count,
                'unprocessed_files': len(unprocessed_files),
                'processing_completion_rate': round((processed_files_count / processable_files * 100) if processable_files > 0 else 0, 1),
                'total_storage_mb': round(total_size / (1024 * 1024), 2)
            },
            'unprocessed_files': unprocessed_files[:20],  # Limit to first 20
            'recent_files': recent_files[:10],  # Limit to first 10
            'cutoff_date': CUTOFF_DATE.isoformat()
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/status/processing-stats', methods=['GET'])
def get_processing_stats():
    """Get detailed processing statistics"""
    try:
        processed_files = list_processed_files_from_s3()

        # Statistics
        stats = {
            'total_processed': 0,
            'total_tokens': 0,
            'total_inference_time': 0,
            'avg_tokens_per_file': 0,
            'avg_inference_time': 0,
            'processing_by_date': {},
            'processing_by_model': {},
            'token_usage_by_date': {},
            'recent_activity': []
        }

        recent_files = []

        for processed_file in processed_files:
            timestamp_info = parse_timestamp(processed_file['filename'])
            if not timestamp_info:
                continue

            # Skip files before cutoff
            if timestamp_info['datetime'] <= CUTOFF_DATE:
                continue

            # Load file content for detailed stats
            data = load_json_from_s3(processed_file['filename'])
            if not data:
                continue

            stats['total_processed'] += 1

            # Token usage
            total_tokens = data.get('total_token_count', 0)
            stats['total_tokens'] += total_tokens

            # Inference time
            inference_time = data.get('inference_time', 0)
            stats['total_inference_time'] += inference_time

            # Model usage
            model = data.get('model', 'unknown')
            if model not in stats['processing_by_model']:
                stats['processing_by_model'][model] = 0
            stats['processing_by_model'][model] += 1

            # Daily statistics
            date_key = timestamp_info['date']
            if date_key not in stats['processing_by_date']:
                stats['processing_by_date'][date_key] = 0
            stats['processing_by_date'][date_key] += 1

            if date_key not in stats['token_usage_by_date']:
                stats['token_usage_by_date'][date_key] = 0
            stats['token_usage_by_date'][date_key] += total_tokens

            # Recent activity
            recent_files.append({
                'filename': processed_file['filename'],
                'timestamp': timestamp_info['timestamp'],
                'date': timestamp_info['date'],
                'time': timestamp_info['time'],
                'tokens': total_tokens,
                'inference_time': inference_time,
                'model': model,
                'processed_at': processed_file['last_modified'].isoformat()
            })

        # Calculate averages
        if stats['total_processed'] > 0:
            stats['avg_tokens_per_file'] = round(stats['total_tokens'] / stats['total_processed'], 0)
            stats['avg_inference_time'] = round(stats['total_inference_time'] / stats['total_processed'], 1)

        # Sort recent activity
        recent_files.sort(key=lambda x: x['timestamp'], reverse=True)
        stats['recent_activity'] = recent_files[:15]

        return jsonify(stats)

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/status/health', methods=['GET'])
def get_health_status():
    """Get system health status"""
    try:
        health = {
            'status': 'healthy',
            'timestamp': datetime.now().isoformat(),
            'services': {},
            'environment': {}
        }

        # Test S3 connection
        try:
            s3_client = get_s3_client()
            bucket_name = os.environ.get('S3_BUCKET_NAME')
            s3_client.head_bucket(Bucket=bucket_name)
            health['services']['s3'] = {'status': 'healthy', 'bucket': bucket_name}
        except Exception as e:
            health['services']['s3'] = {'status': 'error', 'error': str(e)}
            health['status'] = 'degraded'

        # Check Google API keys
        api_keys_available = 0
        for i in range(1, 5):
            if os.environ.get(f'GOOGLE_API_KEY_{i}'):
                api_keys_available += 1

        health['services']['gemini_api'] = {
            'status': 'healthy' if api_keys_available > 0 else 'error',
            'available_keys': api_keys_available
        }

        if api_keys_available == 0:
            health['status'] = 'unhealthy'

        # Environment info
        health['environment'] = {
            'aws_region': os.environ.get('AWS_REGION', 'not_set'),
            'has_auth_secret': bool(os.environ.get('AUTH_SECRET')),
            'allowed_emails_count': len(os.environ.get('ALLOWED_EMAILS', '').split(',')) if os.environ.get('ALLOWED_EMAILS') else 0
        }

        return jsonify(health)

    except Exception as e:
        return jsonify({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }), 500

@app.route('/api/status/processing-queue', methods=['GET'])
def get_processing_queue():
    """Get current processing queue status (files ready to process)"""
    try:
        # Get all audio files
        audio_files = list_audio_files_from_s3()

        # Get processed files
        processed_files = list_processed_files_from_s3()
        processed_timestamps = set()

        for processed_file in processed_files:
            timestamp_info = parse_timestamp(processed_file['filename'])
            if timestamp_info:
                processed_timestamps.add(timestamp_info['timestamp'])

        # Find files in queue (unprocessed, after cutoff date)
        queue = []

        for audio_file in audio_files:
            filename = audio_file['filename']
            timestamp_info = parse_timestamp_from_audio_filename(filename)

            if not timestamp_info:
                continue

            # Check if after cutoff date
            if timestamp_info['datetime'] <= CUTOFF_DATE:
                continue

            # Check if not already processed
            if timestamp_info['timestamp'] in processed_timestamps:
                continue

            # Add to queue
            queue.append({
                'filename': filename,
                'timestamp': timestamp_info['timestamp'],
                'date': timestamp_info['date'],
                'time': timestamp_info['time'],
                'size': audio_file['size'],
                'size_mb': round(audio_file['size'] / (1024 * 1024), 2),
                'age_days': (datetime.now() - timestamp_info['datetime']).days,
                'last_modified': audio_file['last_modified'].isoformat()
            })

        # Sort by timestamp (oldest first for processing queue)
        queue.sort(key=lambda x: x['timestamp'])

        # Calculate estimated processing time (rough estimate)
        estimated_time_per_file = 120  # 2 minutes average
        total_estimated_time = len(queue) * estimated_time_per_file

        return jsonify({
            'queue_length': len(queue),
            'total_size_mb': sum(f['size_mb'] for f in queue),
            'estimated_processing_time_minutes': total_estimated_time,
            'estimated_completion': (datetime.now() + timedelta(minutes=total_estimated_time)).isoformat() if queue else None,
            'oldest_file_age_days': queue[0]['age_days'] if queue else 0,
            'newest_file_age_days': queue[-1]['age_days'] if queue else 0,
            'queue': queue[:50]  # Limit to first 50 files
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/status/errors', methods=['GET'])
def get_error_log():
    """Get processing errors and issues"""
    try:
        # This would typically check a dedicated error log
        # For now, we'll check for potential issues

        issues = []

        # Check for files that might have processing issues
        audio_files = list_audio_files_from_s3()
        processed_files = list_processed_files_from_s3()

        processed_timestamps = set()
        for processed_file in processed_files:
            timestamp_info = parse_timestamp(processed_file['filename'])
            if timestamp_info:
                processed_timestamps.add(timestamp_info['timestamp'])

        # Look for old unprocessed files (might indicate issues)
        old_threshold = datetime.now() - timedelta(days=7)

        for audio_file in audio_files:
            filename = audio_file['filename']
            timestamp_info = parse_timestamp_from_audio_filename(filename)

            if not timestamp_info:
                issues.append({
                    'type': 'invalid_filename',
                    'filename': filename,
                    'description': 'Filename does not match expected pattern',
                    'severity': 'warning'
                })
                continue

            # Check for old unprocessed files
            if (timestamp_info['datetime'] > CUTOFF_DATE and
                timestamp_info['datetime'] < old_threshold and
                timestamp_info['timestamp'] not in processed_timestamps):

                issues.append({
                    'type': 'stale_unprocessed',
                    'filename': filename,
                    'timestamp': timestamp_info['timestamp'],
                    'age_days': (datetime.now() - timestamp_info['datetime']).days,
                    'description': f'File older than 7 days but not processed',
                    'severity': 'warning'
                })

        # Check for unusually large files
        for audio_file in audio_files:
            if audio_file['size'] > 100 * 1024 * 1024:  # > 100MB
                issues.append({
                    'type': 'large_file',
                    'filename': audio_file['filename'],
                    'size_mb': round(audio_file['size'] / (1024 * 1024), 1),
                    'description': f'Unusually large file ({round(audio_file["size"] / (1024 * 1024), 1)}MB)',
                    'severity': 'info'
                })

        return jsonify({
            'total_issues': len(issues),
            'issues_by_severity': {
                'error': len([i for i in issues if i['severity'] == 'error']),
                'warning': len([i for i in issues if i['severity'] == 'warning']),
                'info': len([i for i in issues if i['severity'] == 'info'])
            },
            'issues': issues[:20]  # Limit to first 20 issues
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