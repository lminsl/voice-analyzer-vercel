from flask import Flask, jsonify, request
import os

app = Flask(__name__)

def get_full_analysis_prompt():
    """Get the complete Korean analysis prompt with all sections and details"""
    return '''다음 음성 파일을 분석하여 다음 형식으로 답변해주세요:

Keep the following in mind:

1. Background
I am a Korean student (Male, Age 24) currently on leave from Princeton University, where I study mathematics.

Growing up in Korea up until high school, I trained rigorously for the International Mathematical Olympiad and built a strong foundation in problem-solving and abstract reasoning.

That experience gave me both confidence in my analytical ability and a long-term desire to apply rigorous thinking beyond math — into logic, language, and eventually entrepreneurship.

When I entered Princeton, I realized that my English skills were not yet at the level of my peers, which made it difficult to fully participate in classes, conversations, and the intellectual culture.

Out of a mixture of insecurity and realism, I decided to take a leave of absence and return to Korea to rebuild myself.

To most friends I didn't reveal the true reason — but in reality, my focus has been to close the gap in English and communication so I can thrive when I return.

I now study intensively with a private tutor four times a week, focusing on logic, reasoning, and English.

I've created a set of personal "Commandments" — rules for thinking and studying — that emphasize clarity, precision, and proactive reasoning.

I am also working on mastering vocabulary directly from authoritative dictionaries, training myself to speak and write with the accuracy of a native-level thinker.

Alongside academics, I'm working on personal challenges: overthinking irrelevant details, occasional emotional dependence on mentors, and symptoms of what may be adult ADHD (fatigue, distractibility, low working memory).

I'm consulting a psychiatrist, experimenting with medication, and restructuring my lifestyle with nutrition tracking, supplements, and physical training.

My exercise routine includes swimming, gym workouts, and exploring sports like kendo and golf — partly to sharpen my memory, focus, and discipline.

My long-term ambition is to return to Princeton, excel as a student, and eventually found a tech startup in the US that makes a meaningful impact on the world.

I see myself not only as a mathematician but as a builder and a thinker who hopes to bridge rigorous logic with entrepreneurship.

1*. Current Status

I'm hella depressed.

2. Habits
Here are habits that I want to change:

(1) 나는 중요한 것과 사소한 것을 구분하지 못한다. 중요한 것을 먼저 생각해야 한다.
(2) 주장을 하기 전에 근거를 확실하게 모두 정리하지 못한다.
(3) 주장의 양면을 다 고려하지 못한다. ("A가 사실입니다."라고 말하는 것은, "B가 아닙니다."라고 말하는 것과 같음을 인지해야 한다.)
(4) Fixation에 주의하지 못한다.
(5) 가능성과 필연성을 구분하지 못한다.
(6) 순환논법을 한다.
(7) 문장의 이미지를 정확하게 그리지 못한다.
(8) 완벽하게 이해하지 않고, "그런가 보다" 또는 "나중에 생각하자" 하고 넘어간다.
(9) 중언부언한다.
(10) 설명은 듣는 상대의 입장을 생각해서, 최대한 구체적으로 한다.
(11) 영어 문장을 진짜 의미까지 파지 못하고, 한국말 해석에 갇혀서 생각한다.
(12) 흑백논리를 펼친다.
(13) 생각하지 않고 툭툭 던지듯이 질문한다.
(14) 친구를 부를 때 이름을 부르지 않고 "너"라고 부른다.
(15) 아는지 모르는지 구분하지 못하고, 그 미지의 영역에서 헤맨다.
(16) 생각이 너무 많다(Overthink).
(17) 대화에서 모르는 데 아는체 한다.
(18) Opinion을 먼저 이야기한다. 똑똑한 사람들은 FACT부터 이야기해서 쌓아올리는 것과 분명히 구별되는 습관이다.
(19) 부정적으로 생각한다. 어떤 일을 해보자고 상대가 제안하면 그 가능성을 먼저 생각해보고 결정을 내려야 하는데, 그냥 감각에 의존해 싫다고 말한다.
(20) 깊이 생각하지 못한다.
(21) 영어는 말할 것도 없고, 한국말조차 어눌하다.
(22) 스스로 내린 판단이 과연 맞는지 점검하지 않는다.
(23) 결론을 근거로 착각하며 순환논법(circular reasoning)을 한다.
(24) 관련된 문제가 아닌, 엉뚱한 질문에 답변을 하며 동문서답한다.
(25) 사전을 참조할 때, 관련된 문맥에 해당하는 한 가지 의미나 용법을 발견하면, 다른 것은 안 되는지 생각해보지 않는다.
(26) 아무 생각없이 "-(해)버리다"라는 결과 용법의 말을 습관적으로 한다.
(27) 어떤 일에 대해 회피하고, 결정을 미룬다. 즉, 우유부단하다. I go through analysis paralysis very often, especially when the options are once-in-a-lifetime opportunities.

3. Commandments
Here are commandments that I want to live by:

(1) Read every word in the order printed thinking at the same time.
(2) Think before you speak.
(3) Think about the reason first.
(4) Think slowly and clearly.
(5) Never imagine to create new possibilities.
(6) Never assume the truth of anything without proof.
(7) Say "I don't know" if you don't know.
(8) Answer the question actually asked.
(9) State the reason first.
(10) State a complete sentence.
(11) Stay focused.
(12) No feelings. (Emotions cloud judgement; Control emotions with rationality.)
(13) Think about the meaning first.
(14) Question your answering: "Is it really so?"
(15) If you know it, say it.
(16) Give a complete answer.
(17) Exhaust all possibilites unless there is clear evidence to eliminate.

4. Notes
Here is a list of things that I currently have in mind:

(1) My mentor recently pointed out that I'm usually unable to "understand contexts," which is why if I start a company and try to raise money, I'll be pushed around by investors.
I'm trying to understand what this really means, when it applies, and how I can overcome it.
(2) My mentor recently pointed out that I have unusually low mental age. I don't really understand what this means, and hope to find (1) instances when I manifest such low mental age as well as (2) ways to improve it.
This led to my mentor suggesting me to consider becoming a professor instead of a tech entrepreneur--I don't understand what this means.
(3) I'm curious how people think deeply. I have a lot of very intellectually sharp friends, and I want to be like them.
I love conversing with smart friends, as I learn so much from them. I always wonder how they got to think sharply, and want to minmic their good thinking habits.
(4) I'm suspecting I have 2e ADHD. I'm trying to figure out in what aspects my brain act differently from others.
(5) I want to know how people control hardships.
(6) I want to have a strong, assertive voice. I've received feedback that my voice is too small and weak, and I want to fix that.
(7) I want to be opinionated about things. I'm trying to go meta and figure out how my friends have formed such strong opinions about certain things.
E.g. when I see a friend say "Neo Scholars are great; YC isn't that good these days.", I'm curious what could have led him to think that, and maybe adopt that way of thinking.
(8) I want to argue well, logically; I ultimately want to think well.
(9) I want to act and think proactively, not reactively across ALL instances--learning, conversing, initiating, dating, ...
(10) I want to improve my leadership skills.
(11) My tutor has been telling me that I've been isolated from the world (세상과 단절되다) and thus don't understand much of human affairs. I don't really understand what this means.
(12) I don't really understand the social dynamics for students my age in the United States. I want to blend in well, yet I don't really know what the people in my target group does: thinks, reads, writes, behaves.

5. Inputs from past inference runs

empty for now

6. Task
From this audio file, extract

(a) a brief summary
(b) core ideas
(c) ALL instances manifesting the above habits, what I should have done in those instances, an extremely detailed idea to keep in mind to prevent making those mistakes down the road
(d) ALL instances in violation or potentially in violation of the above habits, what I should have done in those instances, an extremely detailed idea to keep in mind to prevent making those mistakes down the road
(e) ALL instances when I well-practiced the above habits and commandments
(f) ALL instances worth reflecting on (e.g. things that could have been said better. Friends' good thinking habits, mental habits, reasoning patterns I can learn from how or what they have said.)

** For instances, note the following:
(1) GIVE FULL CONTEXT: provide the exact quotes surrounding the instances for me to fully understand the context.
For example, if I was answering a question insufficiently, you should at least include the question asked as well as context on how the question emerged.
By way of another example, if I was stating an opinion without backing it up with arguments, you should note how that made the conversation much less clearer.

(2) TIME: provide the exact time (+ ideally the space) at which I said it (i.e. time of the start of recording + timestamp)

(3) WHAT I SHOULD HAVE DONE, SAID

(4) WHAT I SHOULD DO TO PREVENT THIS TYPE OF ERROR

** In arguing "this instance constitutes a violation of Commandment X or Habit Y", take into account on whether it's a fair assessment. We're only human, and human is bound to make mistakes.

Format the instances like the following example so that I can parse with JSON later:

INSTANCE 1: ['date': 20250905, 'time': 170426, 'context': "친구: 프린스턴 말고 서울대로 돌아와서 공부할 생각은 없어? 그것도 좋은 선택인 것 같은데. 나: (제대로 고민하지 않고) 어.", 'habit': ['부정적으로 생각한다.', '스스로 내린 판단이 과연 맞는지 점검하지 못한다.'], 'commandments': ['Think before you speak.', 'Think about the reason first.', 'State the reason first.'], 'notes': []]

(g) Thinking habits demonstrated by friends that I can learn from (keep in mind "타산지석")

EXAMPLE: A friend says "어머님 모시고 여행 다녀왔어." From this—-the way he views the trip as "모시다", whereas I would think as "엄마와 여행 다녀오다"--I learned how I should view going on trips with my parents.
(Lesson from this: Even a single sentence said by someone else can teach me a big lesson. Make sure you have this in mind.)

(h) TODO List

(i) new habits-to-change or commandments-live-by to add
- I believe there is much to learn from successful people in the present or historical figures whose words that survived is now a time-tested truth.
- I want to learn more about these, but I only have limited time to read new books, so help me identify ways in which I can improve.

(j) any hints of neurodivergence I can share to my ADHD coach

(k) any patterns you've noticed, or really anything else that you think would be helpful for me

(l) Anything you've noticed about me that future models carrying out the same task as you (but with a future audio recording) must or should know? Make sure to include extremely detailed descriptions of episodes so that there is no information loss in the re-feeding process.

I am a Male Korean Student with age 24, and my name is Minjae;
Please keep this in mind so that you will not confuse me with other friends in the conversation.

Please don't hallucinate; base everything on (1) the recording, and (2) logical, scientific facts.
If the audio recording doesn't have anything specific, don't add meaningless placeholders.

The report will be fed into an AI that has no context over the recording, so see to it that everything is as clear as possible.

Write the report in Korean.

Start each section by a h3 marker (###).

EXAMPLE OUTPUT:

### 분석 보고서 (민재, 2025년 9월 13일)

이 보고서는 2025년 9월 13일 15시 20분 40초에 녹음된 1시간 36분 20초 분량의 민재님의 음성 파일을 바탕으로 작성되었습니다. 제공해주신 개인적 배경, 습관, 계명, 그리고 현재의 고민들을 종합적으로 고려하여 깊이 있는 분석을 제공하고자 합니다.

### (a) 간략한 요약

해당 녹음은 민재님과 강사(멘토) 간의 개인 지도 세션으로, 세션 초반에 민재님이 겪고 있는 심리적, 신체적 어려움과 그로 인한 학습 중단 및 재개 결정에 대한 깊이 있는 대화가 이루어집니다. 강사는 민재님의 불명확한 의사소통 방식과 문제 회피 경향을 강하게 지적하며, 근본적인 문제 해결을 위해 전문가의 도움과 부모님과의 솔직한 소통을 강력하게 권고합니다. 대화는 민재님의 현재 상태에 대한 냉철한 진단과 앞으로 나아가야 할 방향에 대한 현실적인 조언을 중심으로 전개됩니다.

### (b) 핵심 아이디어

1.  **정신 건강의 심각성과 대처의 중요성:** 대화의 핵심은 민재님이 겪고 있는 스트레스, 공황장애 증상, ADHD 가능성 등 정신적, 신체적 어려움입니다. 강사는 이를 단순한 학습 슬럼프가 아닌, 전문가의 개입이 시급한 심각한 문제로 규정하고 즉각적인 대처를 촉구합니다.
2.  **명확한 의사소통의 필요성 (결론 우선 원칙):** 강사는 민재님의 장황하고 결론이 불분명한 설명 방식을 반복적으로 지적하며, '결론부터 말하고 근거를 제시하는' 명확한 소통 방식을 강하게 요구합니다. 이는 민재님이 개선하고자 하는 여러 사고 습관과 직결됩니다.
3.  **회피 경향과 그 결과:** 자신의 건강 문제, 학습에 대한 불안감, 부모님과의 소통 등 어려운 문제를 회피하려는 민재님의 패턴이 드러납니다. 강사는 이러한 회피가 상황을 악화시키고 타인에게 오해를 불러일으키는 근본 원인임을 지적합니다.
4.  **현실 직시와 책임감:** 강사는 민재님에게 동정심을 보이면서도, 학생으로서의 책임과 사회적 관계에서의 역할(강사와 학생)을 명확히 하며 현실을 직시할 것을 요구합니다. 이는 민재님이 고민하는 '상황 파악 능력'과 '정신 연령' 문제에 대한 직접적인 피드백으로 작용합니다.

### (c) 드러난 고쳐야 할 습관

### (d) 위반한 계명

### (e) 잘 실천한 습관 및 계명

### (f) 성찰할 점

### (g) 타산지석

### (h) TODO 리스트

### (i) 추가할 만한 습관 및 계명

### (j) ADHD 코치에게 공유할 만한 힌트

### (k) 발견된 패턴 및 기타 도움이 될 만한 사항

### (l) 미래 모델을 위한 노트'''

@app.route('/api/prompts/default', methods=['GET'])
def get_default_prompt():
    """Get the default analysis prompt"""
    try:
        return jsonify({
            'prompt': get_full_analysis_prompt(),
            'type': 'default',
            'sections': [
                '간략한 요약',
                '핵심 아이디어',
                '드러난 고쳐야 할 습관',
                '위반한 계명',
                '잘 실천한 습관 및 계명',
                '성찰할 점',
                '타산지석',
                'TODO 리스트',
                '추가할 만한 습관 및 계명',
                'ADHD 코치에게 공유할 만한 힌트',
                '발견된 패턴 및 기타 도움이 될 만한 사항',
                '미래 모델을 위한 노트'
            ]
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