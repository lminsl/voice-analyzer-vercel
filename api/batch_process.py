from flask import Flask, jsonify, request
import json
import os
import tempfile
import re
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
import itertools
import time
import boto3
import google.generativeai as genai
from mutagen.mp4 import MP4
import traceback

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

def list_audio_files_from_s3():
    """List M4A audio files from S3 bucket"""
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
                        'key': key,
                        'size': obj['Size'],
                        'last_modified': obj['LastModified'].isoformat()
                    })

        return files
    except Exception as e:
        print(f"Error listing S3 audio files: {e}")
        return []

def check_if_already_processed(timestamp):
    """Check if a recording with this timestamp already exists in output"""
    try:
        s3_client = get_s3_client()
        bucket_name = os.environ.get('S3_BUCKET_NAME')

        response = s3_client.head_object(
            Bucket=bucket_name,
            Key=f'output/json/{timestamp}.json'
        )
        return True
    except:
        return False

def download_audio_file(filename):
    """Download audio file from S3 to temporary file and return path and duration"""
    try:
        s3_client = get_s3_client()
        bucket_name = os.environ.get('S3_BUCKET_NAME')

        # Create temporary file
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.m4a')

        s3_client.download_file(
            bucket_name,
            f'data/{filename}',
            temp_file.name
        )

        # Get duration using mutagen
        try:
            audio_info = MP4(temp_file.name)
            duration_seconds = audio_info.info.length
        except:
            duration_seconds = 0

        return temp_file.name, duration_seconds
    except Exception as e:
        print(f"Error downloading {filename}: {e}")
        return None, 0

class GeminiClient:
    """Gemini client for batch processing"""

    def __init__(self, api_key_num=1):
        api_key = os.environ.get(f'GOOGLE_API_KEY_{api_key_num}')
        if not api_key:
            raise ValueError(f"GOOGLE_API_KEY_{api_key_num} not found in environment variables")

        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')

    def analyze_audio_file(self, audio_file_path, prompt):
        """Analyze audio file with Gemini"""
        try:
            # Upload file to Gemini
            audio_file = genai.upload_file(audio_file_path)

            # Generate content
            start_time = datetime.now()
            response = self.model.generate_content([prompt, audio_file])
            end_time = datetime.now()

            # Clean up uploaded file
            genai.delete_file(audio_file.name)

            return {
                'response': response,
                'inference_time': (end_time - start_time).total_seconds(),
                'start_time': start_time,
                'end_time': end_time
            }
        except Exception as e:
            print(f"Error analyzing audio: {e}")
            return None

def get_full_analysis_prompt(filename):
    """Get the complete analysis prompt with filename context"""
    timestamp_info = parse_timestamp_from_filename(filename)
    if timestamp_info:
        D = timestamp_info['timestamp'][:8]
        T = timestamp_info['timestamp'][8:] if len(timestamp_info['timestamp']) > 8 else "(undefined)"
    else:
        D = filename[:8] if len(filename) >= 8 else "unknown"
        T = "(undefined)"

    # Import the full prompt from prompts.py
    from prompts import get_full_analysis_prompt
    base_prompt = get_full_analysis_prompt()

    # Add the intro formatting
    formatted_prompt = base_prompt.format(intro=f"This is a recording of me I want to analyze, recorded at date = {D}, time = {T}")

    return formatted_prompt

def process_single_file(filename, api_key_num, min_duration_minutes=5, lock=None):
    """Process a single audio file"""
    result = {
        'filename': filename,
        'success': False,
        'message': '',
        'timestamp': None,
        'error': None
    }

    try:
        # Parse timestamp
        timestamp_info = parse_timestamp_from_filename(filename)
        if not timestamp_info:
            result['message'] = 'Invalid filename format'
            return result

        result['timestamp'] = timestamp_info['timestamp']

        # Check cutoff date
        if timestamp_info['datetime'] <= CUTOFF_DATE:
            result['message'] = 'Recording too old (before cutoff date)'
            return result

        # Check if already processed
        if check_if_already_processed(timestamp_info['timestamp']):
            result['message'] = 'Already processed'
            return result

        # Download and check duration
        temp_path, duration_seconds = download_audio_file(filename)
        if not temp_path:
            result['message'] = 'Failed to download audio file'
            return result

        try:
            if duration_seconds < (min_duration_minutes * 60):
                result['message'] = f'Audio too short ({duration_seconds/60:.1f} min < {min_duration_minutes} min)'
                return result

            # Get prompt
            prompt = get_full_analysis_prompt(filename)

            # Process with Gemini
            if lock:
                with lock:
                    gemini_client = GeminiClient(api_key_num)
            else:
                gemini_client = GeminiClient(api_key_num)

            analysis_result = gemini_client.analyze_audio_file(temp_path, prompt)

            if not analysis_result:
                result['message'] = 'Gemini analysis failed'
                return result

            response = analysis_result['response']

            # Create result data
            analysis_data = {
                'filename': filename,
                'timestamp': timestamp_info['timestamp'],
                'raw_response': str(response),
                'raw_response_text': response.text,
                'response': None,  # Will be populated by parser
                'model': 'gemini-2.0-flash-exp',
                'prompt_token_count_text': str(response.usage_metadata.prompt_tokens_details[0]),
                'prompt_token_count_audio': str(response.usage_metadata.prompt_tokens_details[1]),
                'prompt_token_count_total': response.usage_metadata.prompt_token_count,
                'thoughts_token_count': response.usage_metadata.thoughts_token_count,
                'total_token_count': response.usage_metadata.total_token_count,
                'inference_time': analysis_result['inference_time'],
                'prompt': prompt,
                'created_at': datetime.now().isoformat()
            }

            # Parse sections from response
            try:
                from src.analysis.parser import extract_sections
                structured_content = extract_sections(response.text)
                analysis_data['parsed_response'] = structured_content
            except Exception as e:
                print(f"Warning: Section parsing failed for {filename}: {e}")

            # Save to S3
            s3_client = get_s3_client()
            bucket_name = os.environ.get('S3_BUCKET_NAME')

            s3_client.put_object(
                Bucket=bucket_name,
                Key=f'output/json/{timestamp_info["timestamp"]}.json',
                Body=json.dumps(analysis_data, ensure_ascii=False, indent=2),
                ContentType='application/json'
            )

            # Also save markdown version
            markdown_content = f"""
-----------------------METADATA-----------------------
Inference start time: {analysis_result['start_time']}, total time: {timedelta(seconds=analysis_result['inference_time'])}

{response.usage_metadata}
-----------------------------------------------------

{response.text}
"""

            s3_client.put_object(
                Bucket=bucket_name,
                Key=f'output/markdown/{filename}.md',
                Body=markdown_content,
                ContentType='text/markdown'
            )

            result['success'] = True
            result['message'] = 'Successfully processed'
            result['tokens_used'] = response.usage_metadata.total_token_count
            result['inference_time'] = analysis_result['inference_time']

        finally:
            # Clean up temporary file
            if temp_path and os.path.exists(temp_path):
                os.unlink(temp_path)

    except Exception as e:
        result['error'] = str(e)
        result['message'] = f'Processing error: {str(e)}'
        print(f"Error processing {filename}: {e}")
        print(traceback.format_exc())

    return result

@app.route('/api/batch/process', methods=['POST'])
def batch_process_files():
    """Process multiple audio files in batch"""
    try:
        data = request.get_json() or {}

        # Parameters
        cutoff_date = data.get('cutoff_date', 20250923)  # YYYYMMDD format
        min_duration = data.get('min_duration_minutes', 5)
        max_workers = min(data.get('max_workers', 4), 4)  # Limit to 4 workers max
        force_reprocess = data.get('force_reprocess', False)
        parallel = data.get('parallel', True)
        specific_files = data.get('files', [])  # Process only specific files if provided

        # Get list of files to process
        all_files = list_audio_files_from_s3()

        files_to_process = []
        for file_info in all_files:
            filename = file_info['filename']

            # Filter by specific files if provided
            if specific_files and filename not in specific_files:
                continue

            # Parse timestamp
            timestamp_info = parse_timestamp_from_filename(filename)
            if not timestamp_info:
                continue

            # Filter by cutoff date
            file_date = int(timestamp_info['timestamp'][:8])
            if file_date <= cutoff_date:
                continue

            # Check if already processed (unless force reprocess)
            if not force_reprocess and check_if_already_processed(timestamp_info['timestamp']):
                continue

            files_to_process.append(filename)

        if not files_to_process:
            return jsonify({
                'success': True,
                'message': 'No files to process',
                'results': [],
                'summary': {
                    'total_files': 0,
                    'processed': 0,
                    'skipped': 0,
                    'errors': 0
                }
            })

        # Get available API keys
        api_keys = []
        for i in range(1, 5):  # Check for API keys 1-4
            key = os.environ.get(f'GOOGLE_API_KEY_{i}')
            if key:
                api_keys.append(i)

        if not api_keys:
            return jsonify({'error': 'No Google API keys found'}), 500

        max_workers = min(max_workers, len(api_keys))

        print(f"Starting batch processing: {len(files_to_process)} files, {max_workers} workers, API keys: {api_keys}")

        results = []

        if parallel and len(files_to_process) > 1:
            # Parallel processing
            lock = Lock()
            api_key_cycle = itertools.cycle(api_keys)

            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                # Submit all jobs
                future_to_filename = {
                    executor.submit(
                        process_single_file,
                        filename,
                        next(api_key_cycle),
                        min_duration,
                        lock
                    ): filename
                    for filename in files_to_process
                }

                # Process completed jobs
                for future in as_completed(future_to_filename):
                    filename = future_to_filename[future]
                    try:
                        result = future.result()
                        results.append(result)

                        # Rate limiting
                        if result['success']:
                            time.sleep(2)  # 2 second delay between successful completions

                    except Exception as e:
                        results.append({
                            'filename': filename,
                            'success': False,
                            'message': f'Future execution error: {str(e)}',
                            'error': str(e)
                        })
        else:
            # Sequential processing
            api_key_index = 0
            for filename in files_to_process:
                api_key_num = api_keys[api_key_index % len(api_keys)]
                result = process_single_file(filename, api_key_num, min_duration)
                results.append(result)

                # Rate limiting and API key rotation
                if result['success']:
                    time.sleep(60)  # 60 second delay for sequential processing
                api_key_index += 1

        # Calculate summary
        successful = sum(1 for r in results if r['success'])
        skipped = sum(1 for r in results if 'already processed' in r['message'].lower() or 'too old' in r['message'].lower())
        errors = len(results) - successful - skipped

        return jsonify({
            'success': True,
            'message': f'Batch processing completed: {successful}/{len(files_to_process)} files processed',
            'results': results,
            'summary': {
                'total_files': len(files_to_process),
                'processed': successful,
                'skipped': skipped,
                'errors': errors,
                'total_tokens_used': sum(r.get('tokens_used', 0) for r in results if r['success']),
                'total_time': sum(r.get('inference_time', 0) for r in results if r['success'])
            },
            'parameters': {
                'cutoff_date': cutoff_date,
                'min_duration_minutes': min_duration,
                'max_workers': max_workers,
                'parallel': parallel,
                'force_reprocess': force_reprocess
            }
        })

    except Exception as e:
        return jsonify({
            'error': str(e),
            'traceback': traceback.format_exc()
        }), 500

@app.route('/api/batch/files', methods=['GET'])
def list_processable_files():
    """List all audio files that can be processed"""
    try:
        cutoff_date = request.args.get('cutoff_date', 20250923, type=int)
        include_processed = request.args.get('include_processed', False, type=bool)

        all_files = list_audio_files_from_s3()
        processable_files = []

        for file_info in all_files:
            filename = file_info['filename']

            # Parse timestamp
            timestamp_info = parse_timestamp_from_filename(filename)
            if not timestamp_info:
                continue

            # Filter by cutoff date
            file_date = int(timestamp_info['timestamp'][:8])
            if file_date <= cutoff_date:
                continue

            # Check if already processed
            already_processed = check_if_already_processed(timestamp_info['timestamp'])

            if not include_processed and already_processed:
                continue

            # Get duration if possible
            duration_minutes = 0
            try:
                temp_path, duration_seconds = download_audio_file(filename)
                if temp_path:
                    duration_minutes = duration_seconds / 60
                    os.unlink(temp_path)
            except:
                pass

            processable_files.append({
                'filename': filename,
                'timestamp': timestamp_info['timestamp'],
                'date': timestamp_info['date'],
                'time': timestamp_info['time'],
                'size': file_info['size'],
                'duration_minutes': round(duration_minutes, 1),
                'already_processed': already_processed,
                'last_modified': file_info['last_modified']
            })

        # Sort by timestamp descending (newest first)
        processable_files.sort(key=lambda x: x['timestamp'], reverse=True)

        return jsonify({
            'files': processable_files,
            'total': len(processable_files),
            'summary': {
                'unprocessed': sum(1 for f in processable_files if not f['already_processed']),
                'processed': sum(1 for f in processable_files if f['already_processed']),
                'total_duration': sum(f['duration_minutes'] for f in processable_files),
                'total_size_mb': sum(f['size'] for f in processable_files) / (1024 * 1024)
            }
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