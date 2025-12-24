from flask import Flask, jsonify, request
import json
import os
import tempfile
from datetime import datetime
import boto3
import google.generativeai as genai

app = Flask(__name__)

def get_s3_client():
    """Get S3 client with credentials from environment variables"""
    return boto3.client('s3',
        aws_access_key_id=os.environ.get('AWS_ACCESS_KEY_ID'),
        aws_secret_access_key=os.environ.get('AWS_SECRET_ACCESS_KEY'),
        region_name=os.environ.get('AWS_REGION', 'us-east-1')
    )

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

def save_json_to_s3(data, filename):
    """Save JSON file to S3"""
    try:
        s3_client = get_s3_client()
        bucket_name = os.environ.get('S3_BUCKET_NAME')

        s3_client.put_object(
            Bucket=bucket_name,
            Key=f'output/json/{filename}',
            Body=json.dumps(data, ensure_ascii=False, indent=2),
            ContentType='application/json'
        )

        return True
    except Exception as e:
        print(f"Error saving {filename} to S3: {e}")
        return False

def download_audio_from_s3(audio_filename):
    """Download audio file from S3 to temporary file"""
    try:
        s3_client = get_s3_client()
        bucket_name = os.environ.get('S3_BUCKET_NAME')

        # Create temporary file
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.m4a')

        s3_client.download_file(
            bucket_name,
            f'data/{audio_filename}',
            temp_file.name
        )

        return temp_file.name
    except Exception as e:
        print(f"Error downloading {audio_filename} from S3: {e}")
        return None

class GeminiClient:
    """Simplified Gemini client for Vercel environment"""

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
            response = self.model.generate_content([prompt, audio_file])

            # Clean up uploaded file
            genai.delete_file(audio_file.name)

            return response.text
        except Exception as e:
            print(f"Error analyzing audio: {e}")
            return None

@app.route('/api/recordings/<recording_id>/original-prompt', methods=['GET'])
def get_original_prompt(recording_id):
    """Get the original prompt used for a recording"""
    try:
        # For now, return the standard prompt
        # In the future, could track prompt variations
        from prompts import get_full_analysis_prompt

        return jsonify({
            'recording_id': recording_id,
            'original_prompt': get_full_analysis_prompt(),
            'type': 'default'
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/recordings/<recording_id>/reanalyze', methods=['POST'])
def reanalyze_with_custom_prompt(recording_id):
    """Re-analyze a recording with a custom prompt"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400

        custom_prompt = data.get('prompt')
        if not custom_prompt:
            return jsonify({'error': 'Custom prompt is required'}), 400

        # Load original recording to get audio filename
        filename = f"{recording_id}.json"
        recording_data = load_json_from_s3(filename)

        if not recording_data:
            return jsonify({'error': 'Recording not found'}), 404

        # Get original audio filename
        audio_filename = recording_data.get('filename')
        if not audio_filename:
            return jsonify({'error': 'Audio filename not found in recording data'}), 400

        # Download audio file from S3
        temp_audio_path = download_audio_from_s3(audio_filename)
        if not temp_audio_path:
            return jsonify({'error': 'Failed to download audio file'}), 500

        try:
            # Initialize Gemini client and process the audio
            gemini_client = GeminiClient()
            response = gemini_client.analyze_audio_file(temp_audio_path, custom_prompt)

            if not response:
                return jsonify({'error': 'Failed to analyze audio with custom prompt'}), 500

            # Create custom analysis entry
            custom_analysis = {
                'timestamp': datetime.now().isoformat(),
                'prompt': custom_prompt,
                'response': response,
                'type': 'custom'
            }

            # Add custom analysis to existing data
            if 'custom_analyses' not in recording_data:
                recording_data['custom_analyses'] = []

            recording_data['custom_analyses'].append(custom_analysis)

            # Save updated data back to S3
            if not save_json_to_s3(recording_data, filename):
                return jsonify({'error': 'Failed to save custom analysis'}), 500

            return jsonify({
                'success': True,
                'recording_id': recording_id,
                'custom_analysis': custom_analysis,
                'message': 'Recording re-analyzed successfully'
            })

        finally:
            # Clean up temporary file
            if temp_audio_path and os.path.exists(temp_audio_path):
                os.unlink(temp_audio_path)

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/recordings/<recording_id>/history', methods=['GET'])
def get_analysis_history(recording_id):
    """Get analysis history for a recording (original + custom analyses)"""
    try:
        filename = f"{recording_id}.json"
        recording_data = load_json_from_s3(filename)

        if not recording_data:
            return jsonify({'error': 'Recording not found'}), 404

        # Build analysis history
        analyses = []

        # Add original analysis
        original_analysis = {
            'type': 'original',
            'timestamp': recording_data.get('timestamp', recording_id),
            'prompt': 'Default analysis prompt',
            'response': recording_data.get('response', ''),
            'created_at': recording_data.get('timestamp', recording_id)
        }
        analyses.append(original_analysis)

        # Add custom analyses if they exist
        if 'custom_analyses' in recording_data:
            for custom_analysis in recording_data['custom_analyses']:
                analyses.append(custom_analysis)

        # Sort by timestamp (oldest first for history)
        analyses.sort(key=lambda x: x.get('timestamp', x.get('created_at', '')))

        return jsonify({
            'recording_id': recording_id,
            'analyses': analyses,
            'total': len(analyses)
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