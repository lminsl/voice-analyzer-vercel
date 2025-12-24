from flask import Flask, jsonify, request
import json
import re
import os
from datetime import datetime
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

def extract_section_content(response_data, section_name):
    """Extract content from a specific section of the Korean analysis"""

    # If response_data is a dictionary (new format), use direct key lookup
    if isinstance(response_data, dict):
        # Map section names to the keys used in the new format
        section_key_mapping = {
            '간략한 요약': '(a) 간략한 요약',
            '핵심 아이디어': '(b) 핵심 아이디어',
            '드러난 고쳐야 할 습관': '(c) 드러난 고쳐야 할 습관',
            '위반한 계명': '(d) 위반한 계명',
            '잘 실천한 습관 및 계명': '(e) 잘 실천한 습관 및 계명',
            '성찰할 점': '(f) 성찰할 점',
            '타산지석: 남에게서 배울 수 있는 사고 습관': '(g) 타산지석: 친구에게서 배울 수 있는 사고 습관',
            'TODO 리스트': '(h) TODO 리스트',
            '추가할 습관 및 계명': '(i) 추가할 만한 습관 및 계명',
            'ADHD 코치에게 공유할 만한 힌트': '(j) ADHD 코치에게 공유할 만한 힌트',
            '발견된 패턴 및 기타 도움이 될 만한 사항': '(k) 발견된 패턴 및 기타 도움이 될 만한 사항',
            '향후 분석 모델에 대한 참고사항': '(l) 향후 분석 모델에 대한 참고사항',
            '전체 대화 전사본': '(A-2) 전체 대화 전사본',
            '전체 대화 내용': '(m) 전체 대화 내용'
        }

        # Try the mapped key first
        key = section_key_mapping.get(section_name)
        if key and key in response_data:
            content = response_data[key]
            return content if isinstance(content, str) else str(content)

        # Try exact match
        if section_name in response_data:
            content = response_data[section_name]
            return content if isinstance(content, str) else str(content)

        # Try partial matching
        for key, value in response_data.items():
            if section_name.lower() in key.lower():
                return value if isinstance(value, str) else str(value)

        return ""

    # Legacy fallback: parse as text (for old format files)
    response_text = response_data if isinstance(response_data, str) else str(response_data)

    # Define section letters for Korean analysis sections
    section_letters = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l']

    # Try different patterns for each letter
    for letter in section_letters:
        patterns = [
            f"### ({letter}) {section_name}",
            f"### ({letter}) {section_name.replace(' ', ' ?')}",  # Allow for spacing variations
            f"###({letter}) {section_name}",  # No space after ###
        ]

        for pattern in patterns:
            regex = re.compile(pattern, re.IGNORECASE)
            match = regex.search(response_text)
            if match:
                start = match.end()
                # Find the next section or end of text
                next_section_pattern = r'### \([a-l]\)'
                next_match = re.search(next_section_pattern, response_text[start:])
                if next_match:
                    end = start + next_match.start()
                    content = response_text[start:end].strip()
                else:
                    content = response_text[start:].strip()

                return content

    # Fallback: try simpler patterns without letter prefixes
    simple_patterns = [
        f"### {section_name}",
        section_name,
        section_name.replace('및', ''),
        section_name.split()[0] if ' ' in section_name else section_name
    ]

    for pattern in simple_patterns:
        if pattern.lower() in response_text.lower():
            # Basic extraction - find text around the pattern
            lines = response_text.split('\n')
            for i, line in enumerate(lines):
                if pattern.lower() in line.lower() and ('###' in line or section_name in line):
                    # Extract content lines after this header until we hit another section
                    content_lines = []
                    for j in range(i+1, len(lines)):
                        current_line = lines[j].strip()
                        # Stop if we hit another section header
                        if current_line.startswith('### ') and any(letter in current_line for letter in ['(a)', '(b)', '(c)', '(d)', '(e)', '(f)', '(g)', '(h)', '(i)', '(j)', '(k)', '(l)']):
                            break
                        # Stop if we hit a major markdown header
                        if current_line.startswith('## ') or current_line.startswith('# '):
                            break
                        # Add non-empty lines
                        if current_line:
                            content_lines.append(current_line)
                        # Allow some empty lines but stop after too many consecutive ones
                        elif len(content_lines) > 0:
                            content_lines.append('')

                    # Clean up trailing empty lines
                    while content_lines and content_lines[-1] == '':
                        content_lines.pop()

                    if content_lines:
                        return '\n'.join(content_lines)

    return ""

def get_section_from_parsed_response(parsed_response, section_name):
    """Get a specific section from parsed_response with flexible key matching"""
    # Match keys based on section name (flexible matching)
    for key, content in parsed_response.items():
        # Check if the key contains the section name (for cases like "(A-2) 전체 대화 내용 (FULL transcript)")
        if content and (key.endswith(section_name) or section_name in key):
            return content if isinstance(content, str) else str(content)

    return ''

@app.route('/api/aggregations/<section_name>', methods=['GET'])
def get_section_aggregation(section_name):
    """Get aggregated content for a specific analysis section across all recordings"""
    try:
        files = list_json_files_from_s3()
        aggregated_content = []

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

            # Extract content for the requested section
            content = ""

            # Handle different response formats
            if 'parsed_response' in data and isinstance(data['parsed_response'], dict):
                # New format: parsed_response contains structured data
                parsed_response = data['parsed_response']
                content = get_section_from_parsed_response(parsed_response, section_name)
            else:
                # Fall back to old format parsing
                response_data = data.get('response', '')
                content = extract_section_content(response_data, section_name)

            if content and content.strip():
                aggregated_content.append({
                    'id': timestamp_info['timestamp'],
                    'date': timestamp_info['date'],
                    'time': timestamp_info['time'],
                    'filename': filename,
                    'content': content.strip()
                })

        # Sort by timestamp descending (newest first)
        aggregated_content.sort(key=lambda x: x['id'], reverse=True)

        return jsonify({
            'section_name': section_name,
            'recordings': aggregated_content,
            'total': len(aggregated_content),
            'date_range': {
                'from': aggregated_content[-1]['date'] if aggregated_content else None,
                'to': aggregated_content[0]['date'] if aggregated_content else None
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