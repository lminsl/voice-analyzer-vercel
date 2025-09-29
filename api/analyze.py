from flask import Flask, jsonify, request
import json
import os
import sys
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

def upload_file_to_s3(file_data, filename, content_type='audio/m4a'):
    """Upload file data to S3"""
    try:
        s3_client = get_s3_client()
        bucket_name = os.environ.get('S3_BUCKET_NAME')

        key = f'data/{filename}'

        s3_client.put_object(
            Bucket=bucket_name,
            Key=key,
            Body=file_data,
            ContentType=content_type
        )

        return True
    except Exception as e:
        print(f"Error uploading {filename} to S3: {e}")
        return False

def save_analysis_to_s3(analysis_data, filename):
    """Save analysis result to S3"""
    try:
        s3_client = get_s3_client()
        bucket_name = os.environ.get('S3_BUCKET_NAME')

        key = f'output/json/{filename}'

        s3_client.put_object(
            Bucket=bucket_name,
            Key=key,
            Body=json.dumps(analysis_data, ensure_ascii=False, indent=2),
            ContentType='application/json'
        )

        return True
    except Exception as e:
        print(f"Error saving analysis to S3: {e}")
        return False

def download_audio_from_s3(filename):
    """Download audio file from S3 to temporary file"""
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

        return temp_file.name
    except Exception as e:
        print(f"Error downloading {filename} from S3: {e}")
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

def get_default_prompt():
    """Get default analysis prompt"""
    return '''다음 음성 파일을 분석하여 다음 형식으로 답변해주세요:

(a) 간략한 요약
(b) 핵심 아이디어
(c) 드러난 고쳐야 할 습관
(d) 위반한 계명
(e) 잘 실천한 습관 및 계명
(f) 성찰할 점
(g) 타산지석
(h) TODO 리스트
(i) 추가할 만한 습관 및 계명
(j) ADHD 코치에게 공유할 만한 힌트
(k) 발견된 패턴 및 기타 도움이 될 만한 사항
(l) 미래 모델을 위한 노트'''

@app.route('/api/analyze', methods=['POST'])
def analyze_audio():
    """Analyze uploaded audio file"""
    try:
        # Check if file was uploaded
        if 'audio' not in request.files:
            return jsonify({'error': 'No audio file provided'}), 400

        audio_file = request.files['audio']
        if audio_file.filename == '':
            return jsonify({'error': 'No file selected'}), 400

        # Get custom prompt if provided
        custom_prompt = request.form.get('prompt', get_default_prompt())

        # Generate timestamp-based filename
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        audio_filename = f"{timestamp}.m4a"
        json_filename = f"{timestamp}.json"

        # Read file data
        file_data = audio_file.read()

        # Upload audio to S3
        if not upload_file_to_s3(file_data, audio_filename):
            return jsonify({'error': 'Failed to upload audio file'}), 500

        # Create temporary file for analysis
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.m4a')
        temp_file.write(file_data)
        temp_file.close()

        try:
            # Analyze with Gemini
            gemini_client = GeminiClient()
            response = gemini_client.analyze_audio_file(temp_file.name, custom_prompt)

            if not response:
                return jsonify({'error': 'Failed to analyze audio'}), 500

            # Create analysis data
            analysis_data = {
                'timestamp': timestamp,
                'filename': audio_filename,
                'prompt': custom_prompt,
                'response': response,
                'created_at': datetime.now().isoformat(),
                'analysis_type': 'custom' if custom_prompt != get_default_prompt() else 'default'
            }

            # Save to S3
            if not save_analysis_to_s3(analysis_data, json_filename):
                return jsonify({'error': 'Failed to save analysis'}), 500

            return jsonify({
                'success': True,
                'analysis_id': timestamp,
                'message': 'Audio analyzed successfully'
            })

        finally:
            # Clean up temporary file
            os.unlink(temp_file.name)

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