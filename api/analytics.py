from flask import Flask, jsonify, request
import json
import re
import os
from datetime import datetime
import boto3

app = Flask(__name__)

# Configuration
CUTOFF_DATE = datetime(2025, 9, 3)

# Predefined habits and commandments from the original prompt
HABITS = [
    "(1) 나는 중요한 것과 사소한 것을 구분하지 못한다. 중요한 것을 먼저 생각해야 한다.",
    "(2) 주장을 하기 전에 근거를 확실하게 모두 정리하지 못한다.",
    "(3) 주장의 양면을 다 고려하지 못한다. (\"A가 사실입니다.\"라고 말하는 것은, \"B가 아닙니다.\"라고 말하는 것과 같음을 인지해야 한다.)",
    "(4) Fixation에 주의하지 못한다.",
    "(5) 가능성과 필연성을 구분하지 못한다.",
    "(6) 순환논법을 한다.",
    "(7) 문장의 이미지를 정확하게 그리지 못한다.",
    "(8) 완벽하게 이해하지 않고, \"그런가 보다\" 또는 \"나중에 생각하자\" 하고 넘어간다.",
    "(9) 중언부언한다.",
    "(10) 설명은 듣는 상대의 입장을 생각해서, 최대한 구체적으로 한다.",
    "(11) 영어 문장을 진짜 의미까지 파지 못하고, 한국말 해석에 갇혀서 생각한다.",
    "(12) 흑백논리를 펼친다.",
    "(13) 생각하지 않고 툭툭 던지듯이 질문한다.",
    "(14) 친구를 부를 때 이름을 부르지 않고 \"너\"라고 부른다.",
    "(15) 아는지 모르는지 구분하지 못하고, 그 미지의 영역에서 헤맨다.",
    "(16) 생각이 너무 많다(Overthink).",
    "(17) 대화에서 모르는 데 아는체 한다.",
    "(18) Opinion을 먼저 이야기한다. 똑똑한 사람들은 FACT부터 이야기해서 쌓아올리는 것과 분명히 구별되는 습관이다.",
    "(19) 부정적으로 생각한다. 어떤 일을 해보자고 상대가 제안하면 그 가능성을 먼저 생각해보고 결정을 내려야 하는데, 그냥 감각에 의존해 싫다고 말한다.",
    "(20) 깊이 생각하지 못한다.",
    "(21) 영어는 말할 것도 없고, 한국말조차 어눌하다.",
    "(22) 스스로 내린 판단이 과연 맞는지 점검하지 않는다.",
    "(23) 결론을 근거로 착각하며 순환논법(circular reasoning)을 한다.",
    "(24) 관련된 문제가 아닌, 엉뚱한 질문에 답변을 하며 동문서답한다.",
    "(25) 사전을 참조할 때, 관련된 문맥에 해당하는 한 가지 의미나 용법을 발견하면, 다른 것은 안 되는지 생각해보지 않는다.",
    "(26) 아무 생각없이 \"-(해)버리다\"라는 결과 용법의 말을 습관적으로 한다.",
    "(27) 어떤 일에 대해 회피하고, 결정을 미룬다. 즉, 우유부단하다. I go through analysis paralysis very often, especially when the options are once-in-a-lifetime opportunities."
]

COMMANDMENTS = [
    "(1) Read every word in the order printed thinking at the same time.",
    "(2) Think before you speak.",
    "(3) Think about the reason first.",
    "(4) Think slowly and clearly.",
    "(5) Never imagine to create new possibilities.",
    "(6) Never assume the truth of anything without proof.",
    "(7) Say \"I don't know\" if you don't know.",
    "(8) Answer the question actually asked.",
    "(9) State the reason first.",
    "(10) State a complete sentence.",
    "(11) Stay focused.",
    "(12) No feelings. (Emotions cloud judgement; Control emotions with rationality.)",
    "(13) Think about the meaning first.",
    "(14) Question your answering: \"Is it really so?\"",
    "(15) If you know it, say it.",
    "(16) Give a complete answer.",
    "(17) Exhaust all possibilites unless there is clear evidence to eliminate."
]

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

def get_section_from_parsed_response(parsed_response, section_name):
    """Get a specific section from parsed_response with flexible key matching"""
    # Match keys based on section name (flexible matching)
    for key, content in parsed_response.items():
        # Check if the key contains the section name (for cases like "(A-2) 전체 대화 내용 (FULL transcript)")
        if content and (key.endswith(section_name) or section_name in key):
            return content if isinstance(content, str) else str(content)

    return ''

def extract_habit_commandment_mentions(content, items_list, item_type):
    """Extract mentions of habits or commandments from content"""
    mentions = {}

    for i, item in enumerate(items_list, 1):
        # Look for explicit references to numbered items
        patterns = [
            rf'\({i}\)',  # (1), (2), etc.
            rf'습관 {i}',  # 습관 1, etc.
            rf'{item_type} {i}',  # habit 1, commandment 1, etc.
        ]

        count = 0
        for pattern in patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            count += len(matches)

        if count > 0:
            mentions[str(i)] = count

    return mentions

@app.route('/api/analytics/habits-violations', methods=['GET'])
def get_habits_violations_analytics():
    """Get analytics data for habits violations and commandments over time"""
    try:
        daily_counts = {}
        weekly_counts = {}
        habit_details = {}
        commandment_details = {}

        files = list_json_files_from_s3()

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

            # Extract habit violations and commandment violations
            if 'parsed_response' in data and isinstance(data['parsed_response'], dict):
                parsed_response = data['parsed_response']

                # Get habits and commandments sections
                habits_content = get_section_from_parsed_response(parsed_response, '드러난 고쳐야 할 습관')
                commandments_content = get_section_from_parsed_response(parsed_response, '위반한 계명')

                date_key = timestamp_info['date']
                week_key = f"{timestamp_info['datetime'].year}-W{timestamp_info['datetime'].isocalendar()[1]:02d}"

                if date_key not in daily_counts:
                    daily_counts[date_key] = {'habits': {}, 'commandments': {}}
                if week_key not in weekly_counts:
                    weekly_counts[week_key] = {'habits': {}, 'commandments': {}}

                # Process habits
                if habits_content:
                    habit_violations = extract_habit_commandment_mentions(habits_content, HABITS, 'habit')
                    for habit_num, count in habit_violations.items():
                        if habit_num not in daily_counts[date_key]['habits']:
                            daily_counts[date_key]['habits'][habit_num] = 0
                        if habit_num not in weekly_counts[week_key]['habits']:
                            weekly_counts[week_key]['habits'][habit_num] = 0
                        if habit_num not in habit_details:
                            habit_details[habit_num] = {'instances': [], 'total': 0}

                        daily_counts[date_key]['habits'][habit_num] += count
                        weekly_counts[week_key]['habits'][habit_num] += count
                        habit_details[habit_num]['total'] += count
                        habit_details[habit_num]['instances'].append({
                            'date': date_key,
                            'recording_id': timestamp_info['timestamp'],
                            'count': count
                        })

                # Process commandments
                if commandments_content:
                    commandment_violations = extract_habit_commandment_mentions(commandments_content, COMMANDMENTS, 'commandment')
                    for commandment_num, count in commandment_violations.items():
                        if commandment_num not in daily_counts[date_key]['commandments']:
                            daily_counts[date_key]['commandments'][commandment_num] = 0
                        if commandment_num not in weekly_counts[week_key]['commandments']:
                            weekly_counts[week_key]['commandments'][commandment_num] = 0
                        if commandment_num not in commandment_details:
                            commandment_details[commandment_num] = {'instances': [], 'total': 0}

                        daily_counts[date_key]['commandments'][commandment_num] += count
                        weekly_counts[week_key]['commandments'][commandment_num] += count
                        commandment_details[commandment_num]['total'] += count
                        commandment_details[commandment_num]['instances'].append({
                            'date': date_key,
                            'recording_id': timestamp_info['timestamp'],
                            'count': count
                        })

        # Calculate summary statistics
        total_habit_violations = sum(details['total'] for details in habit_details.values())
        total_commandment_violations = sum(details['total'] for details in commandment_details.values())

        # Sort dates for time series
        sorted_dates = sorted(daily_counts.keys())
        sorted_weeks = sorted(weekly_counts.keys())

        return jsonify({
            'daily_counts': daily_counts,
            'weekly_counts': weekly_counts,
            'habit_details': habit_details,
            'commandment_details': commandment_details,
            'summary': {
                'total_habit_violations': total_habit_violations,
                'total_commandment_violations': total_commandment_violations,
                'date_range': {
                    'from': sorted_dates[0] if sorted_dates else None,
                    'to': sorted_dates[-1] if sorted_dates else None
                },
                'most_violated_habit': max(habit_details.items(), key=lambda x: x[1]['total'])[0] if habit_details else None,
                'most_violated_commandment': max(commandment_details.items(), key=lambda x: x[1]['total'])[0] if commandment_details else None
            },
            'habits_list': HABITS,
            'commandments_list': COMMANDMENTS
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