"""
Transcript Server — deploy lên Render.com hoặc chạy local
Setup:
    pip install youtube-transcript-api flask flask-cors
Chạy local:
    python transcript_server.py
Deploy Render:
    Dùng render.yaml đã có sẵn → sau khi deploy lấy URL → điền vào RENDER_TRANSCRIPT_URL trong HTML
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
from youtube_transcript_api import (
    YouTubeTranscriptApi,
    NoTranscriptFound,
    TranscriptsDisabled,
    VideoUnavailable,
)
import re

app = Flask(__name__)
CORS(app)


def clean_text(text):
    return re.sub(r'\s+', ' ', text.replace('\n', ' ')).strip()


@app.route('/transcript')
def get_transcript():
    video_id = request.args.get('v', '').strip()
    # Chấp nhận cả ?v= và ?video_id= để tương thích với cả hai strategy trong HTML
    if not video_id:
        video_id = request.args.get('video_id', '').strip()
    if not video_id or not re.match(r'^[a-zA-Z0-9_-]{11}$', video_id):
        return jsonify({'error': 'Thiếu hoặc sai tham số video ID'}), 400

    # Thứ tự ưu tiên ngôn ngữ
    lang_priority = ['en', 'en-US', 'en-GB', 'en-CA', 'en-AU']

    try:
        transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)

        raw = None

        # 1. Thử lấy transcript tiếng Anh thủ công (độ chính xác cao nhất)
        try:
            t = transcript_list.find_manually_created_transcript(lang_priority)
            raw = t.fetch()
        except Exception:
            pass

        # 2. Thử lấy auto-generated tiếng Anh
        if not raw:
            try:
                t = transcript_list.find_generated_transcript(lang_priority)
                raw = t.fetch()
            except Exception:
                pass

        # 3. Fallback: lấy bất kỳ transcript nào và dịch sang tiếng Anh
        if not raw:
            for t in transcript_list:
                try:
                    raw = t.translate('en').fetch()
                    break
                except Exception:
                    continue

        if not raw:
            return jsonify({'error': 'Không tìm thấy phụ đề cho video này.'}), 404

        sentences = []
        for seg in raw:
            text = clean_text(seg.get('text', seg.text if hasattr(seg, 'text') else ''))
            if not text:
                continue
            start = float(seg.get('start', getattr(seg, 'start', 0)))
            duration = float(seg.get('duration', getattr(seg, 'duration', 3)))
            sentences.append({
                'text': text,
                'start': round(start, 3),
                'end': round(start + duration, 3),
            })

        return jsonify({'sentences': sentences, 'count': len(sentences)})

    except TranscriptsDisabled:
        return jsonify({'error': 'Video này đã tắt phụ đề.'}), 404
    except NoTranscriptFound:
        return jsonify({'error': 'Không tìm thấy phụ đề cho video này.'}), 404
    except VideoUnavailable:
        return jsonify({'error': 'Video không khả dụng hoặc là video riêng tư.'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/health')
def health():
    return jsonify({'status': 'ok', 'message': 'Transcript server đang chạy'})


if __name__ == '__main__':
    print("=" * 55)
    print("  Transcript Server tại http://localhost:5000")
    print("  Test: http://localhost:5000/health")
    print("  Lấy transcript: http://localhost:5000/transcript?v=VIDEO_ID")
    print("  Dừng: Ctrl+C")
    print("=" * 55)
    app.run(host='0.0.0.0', port=5000, debug=False)
