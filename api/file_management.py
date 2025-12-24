from flask import Flask, jsonify, request
import json
import os
import re
from datetime import datetime
import boto3
from werkzeug.utils import secure_filename
from mutagen.mp4 import MP4
import tempfile

app = Flask(__name__)

# Configuration
MAX_FILE_SIZE = 500 * 1024 * 1024  # 500MB
ALLOWED_EXTENSIONS = {'m4a'}

def get_s3_client():
    """Get S3 client with credentials from environment variables"""
    return boto3.client('s3',
        aws_access_key_id=os.environ.get('AWS_ACCESS_KEY_ID'),
        aws_secret_access_key=os.environ.get('AWS_SECRET_ACCESS_KEY'),
        region_name=os.environ.get('AWS_REGION', 'us-east-1')
    )

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def parse_timestamp_from_filename(filename):
    """Extract timestamp from filename like '20250905 173654-*.m4a'"""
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

def get_audio_info(file_path):
    """Get audio file information using mutagen"""
    try:
        audio = MP4(file_path)
        return {
            'duration_seconds': audio.info.length,
            'duration_minutes': round(audio.info.length / 60, 2),
            'bitrate': getattr(audio.info, 'bitrate', None),
            'channels': getattr(audio.info, 'channels', None),
            'sample_rate': getattr(audio.info, 'sample_rate', None)
        }
    except Exception as e:
        print(f"Error reading audio info: {e}")
        return None

@app.route('/api/files/upload', methods=['POST'])
def upload_audio_file():
    """Upload an audio file to S3"""
    try:
        # Check if file was uploaded
        if 'audio' not in request.files:
            return jsonify({'error': 'No audio file provided'}), 400

        file = request.files['audio']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400

        if not allowed_file(file.filename):
            return jsonify({'error': 'Invalid file type. Only M4A files are allowed.'}), 400

        # Secure the filename
        filename = secure_filename(file.filename)

        # Check file size
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)

        if file_size > MAX_FILE_SIZE:
            return jsonify({
                'error': f'File too large. Maximum size is {MAX_FILE_SIZE // (1024*1024)}MB'
            }), 400

        # Create temporary file to analyze before uploading
        with tempfile.NamedTemporaryFile(delete=False, suffix='.m4a') as temp_file:
            file.save(temp_file.name)

            # Get audio information
            audio_info = get_audio_info(temp_file.name)
            if not audio_info:
                os.unlink(temp_file.name)
                return jsonify({'error': 'Invalid audio file format'}), 400

            # Parse timestamp from filename
            timestamp_info = parse_timestamp_from_filename(filename)

            # Generate filename if not in correct format
            if not timestamp_info:
                now = datetime.now()
                generated_filename = f"{now.strftime('%Y%m%d %H%M%S')}-uploaded.m4a"
                timestamp_info = parse_timestamp_from_filename(generated_filename)
                filename = generated_filename

            # Upload to S3
            try:
                s3_client = get_s3_client()
                bucket_name = os.environ.get('S3_BUCKET_NAME')

                with open(temp_file.name, 'rb') as data:
                    s3_client.upload_fileobj(
                        data,
                        bucket_name,
                        f'data/{filename}',
                        ExtraArgs={'ContentType': 'audio/mp4'}
                    )

                # Create metadata
                metadata = {
                    'filename': filename,
                    'original_filename': file.filename,
                    'size': file_size,
                    'timestamp': timestamp_info['timestamp'] if timestamp_info else None,
                    'date': timestamp_info['date'] if timestamp_info else None,
                    'time': timestamp_info['time'] if timestamp_info else None,
                    'audio_info': audio_info,
                    'uploaded_at': datetime.now().isoformat(),
                    'uploaded_via': 'web_api'
                }

                return jsonify({
                    'success': True,
                    'message': 'File uploaded successfully',
                    'file_info': metadata
                })

            except Exception as e:
                return jsonify({
                    'error': f'Failed to upload file: {str(e)}'
                }), 500

            finally:
                # Clean up temporary file
                os.unlink(temp_file.name)

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/files/list', methods=['GET'])
def list_audio_files():
    """List all audio files in S3"""
    try:
        s3_client = get_s3_client()
        bucket_name = os.environ.get('S3_BUCKET_NAME')

        # Get parameters
        include_metadata = request.args.get('include_metadata', False, type=bool)
        date_from = request.args.get('date_from')  # YYYY-MM-DD
        date_to = request.args.get('date_to')     # YYYY-MM-DD

        response = s3_client.list_objects_v2(
            Bucket=bucket_name,
            Prefix='data/'
        )

        files = []
        total_size = 0

        if 'Contents' in response:
            for obj in response['Contents']:
                key = obj['Key']
                filename = os.path.basename(key)

                if not filename.lower().endswith('.m4a'):
                    continue

                file_info = {
                    'filename': filename,
                    'key': key,
                    'size': obj['Size'],
                    'last_modified': obj['LastModified'].isoformat()
                }

                # Parse timestamp
                timestamp_info = parse_timestamp_from_filename(filename)
                if timestamp_info:
                    file_info.update(timestamp_info)

                    # Apply date filters
                    if date_from and timestamp_info['date'] < date_from:
                        continue
                    if date_to and timestamp_info['date'] > date_to:
                        continue

                # Include metadata if requested
                if include_metadata:
                    try:
                        # Download and analyze file (expensive operation)
                        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.m4a')
                        s3_client.download_file(bucket_name, key, temp_file.name)

                        audio_info = get_audio_info(temp_file.name)
                        if audio_info:
                            file_info['audio_info'] = audio_info

                        os.unlink(temp_file.name)
                    except Exception as e:
                        print(f"Warning: Could not get metadata for {filename}: {e}")

                files.append(file_info)
                total_size += obj['Size']

        # Sort by filename (which includes timestamp)
        files.sort(key=lambda x: x['filename'], reverse=True)

        return jsonify({
            'files': files,
            'total_count': len(files),
            'total_size': total_size,
            'total_size_mb': round(total_size / (1024 * 1024), 2),
            'total_duration_minutes': sum(
                f['audio_info']['duration_minutes'] for f in files
                if 'audio_info' in f and f['audio_info']
            ) if include_metadata else None
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/files/<filename>', methods=['GET'])
def get_file_info(filename):
    """Get detailed information about a specific file"""
    try:
        s3_client = get_s3_client()
        bucket_name = os.environ.get('S3_BUCKET_NAME')

        # Check if file exists
        try:
            response = s3_client.head_object(Bucket=bucket_name, Key=f'data/{filename}')
        except:
            return jsonify({'error': 'File not found'}), 404

        # Get basic info
        file_info = {
            'filename': filename,
            'size': response['ContentLength'],
            'last_modified': response['LastModified'].isoformat(),
            'content_type': response.get('ContentType', 'unknown')
        }

        # Parse timestamp
        timestamp_info = parse_timestamp_from_filename(filename)
        if timestamp_info:
            file_info.update(timestamp_info)

        # Get audio metadata
        try:
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.m4a')
            s3_client.download_file(bucket_name, f'data/{filename}', temp_file.name)

            audio_info = get_audio_info(temp_file.name)
            if audio_info:
                file_info['audio_info'] = audio_info

            os.unlink(temp_file.name)
        except Exception as e:
            print(f"Warning: Could not get audio metadata for {filename}: {e}")

        # Check if already processed
        try:
            s3_client.head_object(
                Bucket=bucket_name,
                Key=f'output/json/{timestamp_info["timestamp"]}.json'
            )
            file_info['processed'] = True
        except:
            file_info['processed'] = False

        return jsonify(file_info)

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/files/<filename>', methods=['DELETE'])
def delete_file(filename):
    """Delete an audio file from S3"""
    try:
        s3_client = get_s3_client()
        bucket_name = os.environ.get('S3_BUCKET_NAME')

        # Check if file exists
        try:
            s3_client.head_object(Bucket=bucket_name, Key=f'data/{filename}')
        except:
            return jsonify({'error': 'File not found'}), 404

        # Delete the file
        s3_client.delete_object(Bucket=bucket_name, Key=f'data/{filename}')

        # Also delete associated analysis if it exists
        timestamp_info = parse_timestamp_from_filename(filename)
        if timestamp_info:
            try:
                s3_client.delete_object(
                    Bucket=bucket_name,
                    Key=f'output/json/{timestamp_info["timestamp"]}.json'
                )
            except:
                pass  # Analysis file might not exist

            try:
                s3_client.delete_object(
                    Bucket=bucket_name,
                    Key=f'output/markdown/{filename}.md'
                )
            except:
                pass  # Markdown file might not exist

        return jsonify({
            'success': True,
            'message': f'File {filename} deleted successfully'
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/files/bulk-delete', methods=['POST'])
def bulk_delete_files():
    """Delete multiple files at once"""
    try:
        data = request.get_json()
        if not data or 'filenames' not in data:
            return jsonify({'error': 'No filenames provided'}), 400

        filenames = data['filenames']
        if not isinstance(filenames, list):
            return jsonify({'error': 'Filenames must be a list'}), 400

        s3_client = get_s3_client()
        bucket_name = os.environ.get('S3_BUCKET_NAME')

        results = []
        for filename in filenames:
            try:
                # Delete audio file
                s3_client.delete_object(Bucket=bucket_name, Key=f'data/{filename}')

                # Delete associated analysis files
                timestamp_info = parse_timestamp_from_filename(filename)
                if timestamp_info:
                    try:
                        s3_client.delete_object(
                            Bucket=bucket_name,
                            Key=f'output/json/{timestamp_info["timestamp"]}.json'
                        )
                    except:
                        pass

                    try:
                        s3_client.delete_object(
                            Bucket=bucket_name,
                            Key=f'output/markdown/{filename}.md'
                        )
                    except:
                        pass

                results.append({
                    'filename': filename,
                    'success': True,
                    'message': 'Deleted successfully'
                })

            except Exception as e:
                results.append({
                    'filename': filename,
                    'success': False,
                    'error': str(e)
                })

        successful = sum(1 for r in results if r['success'])

        return jsonify({
            'success': True,
            'message': f'Bulk delete completed: {successful}/{len(filenames)} files deleted',
            'results': results,
            'summary': {
                'total': len(filenames),
                'successful': successful,
                'failed': len(filenames) - successful
            }
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/files/storage-stats', methods=['GET'])
def get_storage_stats():
    """Get storage usage statistics"""
    try:
        s3_client = get_s3_client()
        bucket_name = os.environ.get('S3_BUCKET_NAME')

        stats = {
            'audio_files': {'count': 0, 'size': 0},
            'json_outputs': {'count': 0, 'size': 0},
            'markdown_outputs': {'count': 0, 'size': 0},
            'total': {'count': 0, 'size': 0}
        }

        # Get all objects in bucket
        paginator = s3_client.get_paginator('list_objects_v2')
        pages = paginator.paginate(Bucket=bucket_name)

        for page in pages:
            if 'Contents' not in page:
                continue

            for obj in page['Contents']:
                key = obj['Key']
                size = obj['Size']

                if key.startswith('data/') and key.endswith('.m4a'):
                    stats['audio_files']['count'] += 1
                    stats['audio_files']['size'] += size
                elif key.startswith('output/json/') and key.endswith('.json'):
                    stats['json_outputs']['count'] += 1
                    stats['json_outputs']['size'] += size
                elif key.startswith('output/markdown/') and key.endswith('.md'):
                    stats['markdown_outputs']['count'] += 1
                    stats['markdown_outputs']['size'] += size

                stats['total']['count'] += 1
                stats['total']['size'] += size

        # Convert sizes to MB
        for category in stats.values():
            category['size_mb'] = round(category['size'] / (1024 * 1024), 2)

        return jsonify(stats)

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