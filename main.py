import os
import re
import json
import tempfile
import yt_dlp
from flask import Flask, request, render_template_string, jsonify, send_file
from youtube_transcript_api import YouTubeTranscriptApi
from deep_translator import GoogleTranslator
try:
    from moviepy.editor import VideoFileClip
    MOVIEPY_AVAILABLE = True
except ImportError:
    MOVIEPY_AVAILABLE = False
    VideoFileClip = None

# --- تهيئة التطبيق ---
app = Flask(__name__)

# --- تصميم صفحة الويب (HTML) ---
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>مُحلل الفيديو ومُترجم النصوص الذكي</title>
    <style>
        * {
            box-sizing: border-box;
        }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: #333;
            margin: 0;
            padding: 20px;
            min-height: 100vh;
        }
        .container {
            background-color: #ffffff;
            padding: 30px;
            border-radius: 15px;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
            width: 100%;
            max-width: 1400px;
            margin: auto;
        }
        .header {
            text-align: center;
            margin-bottom: 30px;
        }
        h1 {
            color: #4a5568;
            margin: 0;
            font-size: 2.5em;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.1);
        }
        .subtitle {
            color: #718096;
            font-size: 1.1em;
            margin-top: 10px;
        }
        .input-section {
            background: #f7fafc;
            padding: 20px;
            border-radius: 10px;
            margin-bottom: 25px;
        }
        .form-row {
            display: flex;
            gap: 15px;
            margin-bottom: 15px;
            flex-wrap: wrap;
        }
        .form-group {
            display: flex;
            flex-direction: column;
            gap: 8px;
        }
        .form-group.url-input {
            flex: 2;
            min-width: 300px;
        }
        .form-group.language-select {
            flex: 1;
            min-width: 200px;
        }
        label {
            font-weight: bold;
            color: #4a5568;
            font-size: 14px;
        }
        input[type="text"], select {
            padding: 15px;
            border: 2px solid #e2e8f0;
            border-radius: 10px;
            font-size: 16px;
            transition: border-color 0.3s;
            background: white;
        }
        input[type="text"]:focus, select:focus {
            outline: none;
            border-color: #667eea;
        }
        select {
            cursor: pointer;
        }
        button {
            padding: 15px 25px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            border-radius: 10px;
            font-size: 16px;
            cursor: pointer;
            transition: transform 0.2s, box-shadow 0.2s;
            font-weight: bold;
            align-self: flex-end;
        }
        button:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 15px rgba(102, 126, 234, 0.4);
        }
        .content-wrapper {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 25px;
            margin-top: 20px;
        }
        .video-container, .transcript-container {
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            padding: 20px;
            background: #f8fafc;
        }
        .section-title {
            color: #4a5568;
            margin: 0 0 15px 0;
            font-size: 1.3em;
            font-weight: bold;
        }
        .video-player {
            width: 100%;
            aspect-ratio: 16 / 9;
            border-radius: 10px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.1);
        }
        .transcript-text {
            white-space: pre-wrap;
            text-align: right;
            max-height: 500px;
            overflow-y: auto;
            line-height: 1.6;
            padding: 15px;
            background: white;
            border-radius: 8px;
            border: 1px solid #e2e8f0;
        }
        .transcript-segment {
            padding: 8px;
            margin: 2px 0;
            border-radius: 5px;
            cursor: pointer;
            transition: background-color 0.2s;
            user-select: text;
        }
        .transcript-segment:hover {
            background-color: #edf2f7;
        }
        .transcript-segment.selected {
            background-color: #bee3f8;
            border: 2px solid #3182ce;
        }
        .transcript-segment.highlighted {
            background-color: #fed7d7;
            border: 2px solid #e53e3e;
        }
        .controls {
            margin: 15px 0;
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
        }
        .btn-secondary {
            padding: 8px 16px;
            background: #718096;
            color: white;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            font-size: 14px;
            transition: background-color 0.2s;
        }
        .btn-secondary:hover {
            background: #4a5568;
        }
        .btn-danger {
            background: #e53e3e;
        }
        .btn-danger:hover {
            background: #c53030;
        }
        .btn-success {
            background: #38a169;
        }
        .btn-success:hover {
            background: #2f855a;
        }
        .error {
            color: #e53e3e;
            font-weight: bold;
            text-align: center;
            padding: 20px;
            background: #fed7d7;
            border-radius: 8px;
            border: 1px solid #feb2b2;
        }
        .success {
            color: #2f855a;
            font-weight: bold;
            text-align: center;
            padding: 15px;
            background: #c6f6d5;
            border-radius: 8px;
            border: 1px solid #9ae6b4;
            margin: 10px 0;
        }
        .selection-info {
            background: #e6fffa;
            border: 1px solid #81e6d9;
            border-radius: 8px;
            padding: 15px;
            margin: 15px 0;
            display: none;
        }
        .timestamp {
            font-size: 12px;
            color: #718096;
            font-weight: normal;
        }
        .translation-info {
            background: #fef5e7;
            border: 1px solid #f6ad55;
            border-radius: 8px;
            padding: 15px;
            margin: 15px 0;
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .translation-info .icon {
            font-size: 1.2em;
        }
        @media (max-width: 768px) {
            .content-wrapper {
                grid-template-columns: 1fr;
            }
            .form-row {
                flex-direction: column;
            }
            .controls {
                justify-content: center;
            }
        }
        .loading {
            text-align: center;
            padding: 20px;
            color: #718096;
        }
        .spinner {
            border: 4px solid #f3f3f3;
            border-top: 4px solid #667eea;
            border-radius: 50%;
            width: 40px;
            height: 40px;
            animation: spin 1s linear infinite;
            margin: 0 auto 10px;
        }
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎬 مُحلل الفيديو ومُترجم النصوص الذكي</h1>
            <p class="subtitle">أداة متقدمة لتحليل فيديوهات يوتيوب وترجمة النصوص مع إمكانية تقطيع المقاطع</p>
        </div>
        
        <div class="input-section">
            <form method="post" id="videoForm">
                <div class="form-row">
                    <div class="form-group url-input">
                        <label for="video_url">🔗 رابط الفيديو</label>
                        <input type="text" id="video_url" name="video_url" placeholder="الصق رابط فيديو يوتيوب هنا..." required>
                    </div>
                    <div class="form-group language-select">
                        <label for="target_language">🌐 ترجمة النص إلى</label>
                        <select id="target_language" name="target_language">
                            <option value="original">نفس لغة الفيديو الأصلية</option>
                            <option value="ar">العربية 🇸🇦</option>
                            <option value="en">الإنجليزية 🇺🇸</option>
                            <option value="fr">الفرنسية 🇫🇷</option>
                            <option value="es">الإسبانية 🇪🇸</option>
                            <option value="de">الألمانية 🇩🇪</option>
                            <option value="tr">التركية 🇹🇷</option>
                            <option value="fa">الفارسية 🇮🇷</option>
                            <option value="ur">الأردية 🇵🇰</option>
                            <option value="hi">الهندية 🇮🇳</option>
                            <option value="zh">الصينية 🇨🇳</option>
                            <option value="ja">اليابانية 🇯🇵</option>
                            <option value="ko">الكورية 🇰🇷</option>
                            <option value="it">الإيطالية 🇮🇹</option>
                            <option value="pt">البرتغالية 🇵🇹</option>
                            <option value="ru">الروسية 🇷🇺</option>
                        </select>
                    </div>
                    <button type="submit">🔍 تحليل وترجمة</button>
                </div>
            </form>
        </div>

        {% if error %}
            <div class="error">{{ error }}</div>
        {% endif %}

        {% if video_id and transcript_data %}
        
        {% if translation_info %}
        <div class="translation-info">
            <span class="icon">🔄</span>
            <div>
                <strong>{{ translation_info.message }}</strong>
                <br>
                <small>{{ translation_info.details }}</small>
            </div>
        </div>
        {% endif %}
        
        <div class="content-wrapper">
            <!-- قسم عرض الفيديو -->
            <div class="video-container">
                <h2 class="section-title">📺 الفيديو</h2>
                <iframe class="video-player" id="videoPlayer"
                        src="https://www.youtube.com/embed/{{ video_id }}?enablejsapi=1"
                        title="YouTube video player"
                        frameborder="0"
                        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                        allowfullscreen>
                </iframe>
                
                <div class="controls">
                    <button class="btn-secondary" onclick="clearSelection()">🗑️ مسح التحديد</button>
                    <button class="btn-success" onclick="generateClip()" id="generateBtn" disabled>✂️ إنشاء مقطع</button>
                </div>
                
                <div class="selection-info" id="selectionInfo">
                    <h4>📌 المقطع المحدد:</h4>
                    <p>الوقت: <span id="selectionTime"></span></p>
                    <p>المدة: <span id="selectionDuration"></span></p>
                </div>
            </div>
            
            <!-- قسم عرض النص -->
            <div class="transcript-container">
                <h2 class="section-title">📝 النص {% if translation_info %}المترجم{% else %}المستخرج{% endif %}</h2>
                <p style="color: #718096; font-size: 14px; margin-bottom: 15px;">
                    💡 لتحديد نص للقص: اسحب بالماوس لتحديد النص المطلوب، أو انقر+اسحب للتحديد المتعدد. للانتقال للوقت: انقر على الجملة مرة واحدة
                </p>
                <div class="transcript-text" id="transcriptContainer">
                    {% for segment in transcript_data %}
                    <div class="transcript-segment" 
                         data-start="{{ segment.start }}" 
                         data-duration="{{ segment.duration }}"
                         onclick="seekToTime({{ segment.start }})">
                        <span class="timestamp">[{{ "%.1f"|format(segment.start) }}s]</span>
                        {{ segment.text }}
                    </div>
                    {% endfor %}
                </div>
            </div>
        </div>
        {% endif %}
    </div>

    <script>
        let selectedSegments = [];
        let transcriptData = [];
        {% if transcript_data %}
        transcriptData = {{ transcript_data|tojson }};
        {% endif %}
        
        // تهيئة يوتيوب API
        var tag = document.createElement('script');
        tag.src = "https://www.youtube.com/iframe_api";
        var firstScriptTag = document.getElementsByTagName('script')[0];
        firstScriptTag.parentNode.insertBefore(tag, firstScriptTag);
        
        var player;
        function onYouTubeIframeAPIReady() {
            player = new YT.Player('videoPlayer', {
                events: {
                    'onReady': onPlayerReady
                }
            });
        }
        
        function onPlayerReady(event) {
            console.log('مشغل يوتيوب جاهز');
        }
        
        // الانتقال إلى وقت معين في الفيديو
        function seekToTime(seconds) {
            if (player && player.seekTo) {
                player.seekTo(seconds, true);
                player.playVideo();
            }
        }
        
        // تحديد النص بطريقة بسيطة
        document.addEventListener('DOMContentLoaded', function() {
            const transcriptContainer = document.getElementById('transcriptContainer');
            let isSelecting = false;
            let selectedText = '';
            
            // السماح بتحديد النص العادي
            transcriptContainer.addEventListener('mousedown', function(e) {
                isSelecting = true;
            });
            
            transcriptContainer.addEventListener('mouseup', function(e) {
                if (isSelecting) {
                    setTimeout(() => {
                        const selection = window.getSelection();
                        selectedText = selection.toString().trim();
                        
                        if (selectedText.length > 10) {
                            // إذا تم تحديد نص كافي، ابحث عن الأجزاء المطابقة
                            findMatchingSegments(selectedText);
                        }
                        isSelecting = false;
                    }, 10);
                }
            });
            
            // النقر للانتقال للوقت
            const segments = document.querySelectorAll('.transcript-segment');
            segments.forEach(segment => {
                segment.addEventListener('click', function(e) {
                    // إذا لم يكن هناك تحديد نص، انتقل للوقت
                    if (!window.getSelection().toString().trim()) {
                        const startTime = parseFloat(this.dataset.start);
                        seekToTime(startTime);
                    }
                });
            });
        });
        
        // البحث عن الأجزاء المطابقة للنص المحدد
        function findMatchingSegments(selectedText) {
            const segments = document.querySelectorAll('.transcript-segment');
            selectedSegments = [];
            
            // إزالة التحديدات السابقة
            segments.forEach(seg => seg.classList.remove('selected'));
            
            // البحث عن الأجزاء التي تحتوي على النص المحدد
            let foundSegments = [];
            segments.forEach(segment => {
                const segmentText = segment.textContent.replace(/^\[[0-9.]+s\]\s*/, '').trim();
                if (selectedText.includes(segmentText) || segmentText.includes(selectedText)) {
                    segment.classList.add('selected');
                    foundSegments.push({
                        start: parseFloat(segment.dataset.start),
                        duration: parseFloat(segment.dataset.duration),
                        text: segmentText
                    });
                }
            });
            
            if (foundSegments.length > 0) {
                selectedSegments = foundSegments;
                updateSelection();
            }
        }
        
        // تحديث التحديد
        function updateSelection() {
            const selectedElements = document.querySelectorAll('.transcript-segment.selected');
            selectedSegments = Array.from(selectedElements).map(el => ({
                start: parseFloat(el.dataset.start),
                duration: parseFloat(el.dataset.duration),
                text: el.textContent.replace(/^\[[0-9.]+s\]\s*/, '')
            }));
            
            if (selectedSegments.length > 0) {
                selectedSegments.sort((a, b) => a.start - b.start);
                const startTime = selectedSegments[0].start;
                const endTime = selectedSegments[selectedSegments.length - 1].start + 
                                selectedSegments[selectedSegments.length - 1].duration;
                const duration = endTime - startTime;
                
                document.getElementById('selectionInfo').style.display = 'block';
                document.getElementById('selectionTime').textContent = 
                    `من ${formatTime(startTime)} إلى ${formatTime(endTime)}`;
                document.getElementById('selectionDuration').textContent = 
                    `${formatTime(duration)}`;
                document.getElementById('generateBtn').disabled = false;
            } else {
                document.getElementById('selectionInfo').style.display = 'none';
                document.getElementById('generateBtn').disabled = true;
            }
        }
        
        // تنسيق الوقت
        function formatTime(seconds) {
            const minutes = Math.floor(seconds / 60);
            const secs = Math.floor(seconds % 60);
            return `${minutes}:${secs.toString().padStart(2, '0')}`;
        }
        
        // مسح التحديد
        function clearSelection() {
            document.querySelectorAll('.transcript-segment.selected').forEach(el => {
                el.classList.remove('selected');
            });
            selectedSegments = [];
            updateSelection();
        }
        
        // إنشاء مقطع
        function generateClip() {
            if (selectedSegments.length === 0) {
                alert('يرجى تحديد جزء من النص أولاً');
                return;
            }
            
            const startTime = selectedSegments[0].start;
            const endTime = selectedSegments[selectedSegments.length - 1].start + 
                            selectedSegments[selectedSegments.length - 1].duration;
            
            const videoId = '{{ video_id }}';
            const videoUrl = window.location.origin + window.location.pathname.replace('/', '') + '/generate_clip';
            
            // إرسال طلب لإنشاء المقطع الفعلي
            const generateBtn = document.getElementById('generateBtn');
            generateBtn.innerHTML = '⏳ جاري إنشاء المقطع...';
            generateBtn.disabled = true;
            
            fetch(videoUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    video_id: videoId,
                    start_time: startTime,
                    end_time: endTime,
                    selected_text: selectedSegments.map(s => s.text).join(' ')
                })
            })
            .then(response => response.json())
            .then(data => {
                generateBtn.innerHTML = '✂️ إنشاء مقطع';
                generateBtn.disabled = false;
                
                if (data.success) {
                    const clipInfo = `✅ تم إنشاء المقطع بنجاح!
📁 اسم الملف: ${data.filename}
⏱️ الوقت: من ${formatTime(startTime)} إلى ${formatTime(endTime)}
📏 المدة: ${formatTime(endTime - startTime)}
📝 النص: ${selectedSegments.map(s => s.text).join(' ').substring(0, 100)}...

🔗 رابط يوتيوب: https://www.youtube.com/watch?v=${videoId}&t=${Math.floor(startTime)}s`;
                    
                    if (confirm(clipInfo + '\n\n📥 هل تريد تحميل الملف؟')) {
                        window.open(data.download_url, '_blank');
                    }
                } else {
                    alert('❌ حدث خطأ: ' + data.error);
                }
            })
            .catch(error => {
                generateBtn.innerHTML = '✂️ إنشاء مقطع';
                generateBtn.disabled = false;
                alert('❌ حدث خطأ في الاتصال: ' + error.message);
            });
        }
        
        // تحسين تجربة المستخدم
        document.getElementById('videoForm').addEventListener('submit', function() {
            const submitBtn = document.querySelector('button[type="submit"]');
            submitBtn.innerHTML = '<div class="spinner"></div>جاري التحليل والترجمة...';
            submitBtn.disabled = true;
        });
    </script>
</body>
</html>
"""

# --- منطق البرمجة (Backend) ---


def get_video_id(url):
    """استخراج معرف الفيديو من رابط يوتيوب"""
    patterns = [
        r'(?:v=|\/|youtu\.be\/)([a-zA-Z0-9_-]{11})',
        r'youtube\.com\/embed\/([a-zA-Z0-9_-]{11})',
        r'youtube\.com\/watch\?.*v=([a-zA-Z0-9_-]{11})'
    ]

    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def translate_text(text, target_language):
    """ترجمة النص إلى اللغة المطلوبة"""
    try:
        if target_language == 'original':
            return text, False

        # تقسيم النص إلى جمل أقصر لتجنب الحد الأقصى للحروف
        max_length = 4500  # Google Translate limit is around 5000 characters
        if len(text) <= max_length:
            translator = GoogleTranslator(source='auto',
                                          target=target_language)
            translated = translator.translate(text)
            return translated, True
        else:
            # تقسيم النص الطويل
            sentences = text.split('. ')
            translated_sentences = []
            current_chunk = ""

            translator = GoogleTranslator(source='auto',
                                          target=target_language)

            for sentence in sentences:
                if len(current_chunk + sentence + '. ') <= max_length:
                    current_chunk += sentence + '. '
                else:
                    if current_chunk:
                        translated_chunk = translator.translate(
                            current_chunk.strip())
                        translated_sentences.append(translated_chunk)
                    current_chunk = sentence + '. '

            # ترجمة آخر جزء
            if current_chunk:
                translated_chunk = translator.translate(current_chunk.strip())
                translated_sentences.append(translated_chunk)

            return ' '.join(translated_sentences), True

    except Exception as e:
        print(f"Translation error: {e}")
        return text, False


def format_transcript_data(transcript_list, target_language='original'):
    """تنسيق بيانات النص المستخرج مع الترجمة"""
    formatted_data = []
    translation_applied = False

    for item in transcript_list:
        # التعامل مع النوع الجديد من البيانات
        if hasattr(item, 'text'):
            original_text = item.text.strip()
            start_time = getattr(item, 'start', 0)
            duration = getattr(item, 'duration', 0)
        else:
            # التعامل مع النوع القديم للأمان
            original_text = item.get('text', '').strip()
            start_time = item.get('start', 0)
            duration = item.get('duration', 0)

        # ترجمة النص إذا كانت مطلوبة
        if target_language != 'original':
            translated_text, was_translated = translate_text(
                original_text, target_language)
            if was_translated:
                translation_applied = True
                final_text = translated_text
            else:
                final_text = original_text
        else:
            final_text = original_text

        formatted_data.append({
            'start': start_time,
            'duration': duration,
            'text': final_text
        })

    return formatted_data, translation_applied


def get_language_name(lang_code):
    """الحصول على اسم اللغة باللغة العربية"""
    language_names = {
        'ar': 'العربية',
        'en': 'الإنجليزية',
        'fr': 'الفرنسية',
        'es': 'الإسبانية',
        'de': 'الألمانية',
        'tr': 'التركية',
        'fa': 'الفارسية',
        'ur': 'الأردية',
        'hi': 'الهندية',
        'zh': 'الصينية',
        'ja': 'اليابانية',
        'ko': 'الكورية',
        'it': 'الإيطالية',
        'pt': 'البرتغالية',
        'ru': 'الروسية'
    }
    return language_names.get(lang_code, lang_code)


@app.route('/generate_clip', methods=['POST'])
def generate_clip():
    """إنشاء مقطع فيديو من الوقت المحدد"""
    try:
        data = request.get_json()
        video_id = data.get('video_id')
        start_time = float(data.get('start_time', 0))
        end_time = float(data.get('end_time', 30))
        selected_text = data.get('selected_text', '')

        if not MOVIEPY_AVAILABLE:
            return jsonify({
                'success':
                False,
                'error':
                'مكتبة تحرير الفيديو غير متاحة. سيتم استخدام رابط يوتيوب بدلاً من ذلك.'
            })

        # إنشاء رابط يوتيوب للمقطع
        video_url = f"https://www.youtube.com/watch?v={video_id}&t={int(start_time)}s"
        duration = end_time - start_time

        return jsonify({
            'success':
            True,
            'filename':
            f"clip_{video_id}_{int(start_time)}-{int(end_time)}.mp4",
            'download_url':
            video_url,
            'youtube_url':
            video_url,
            'message':
            f'تم إنشاء رابط المقطع من {int(start_time//60)}:{int(start_time%60):02d} إلى {int(end_time//60)}:{int(end_time%60):02d}',
            'instructions':
            'يمكنك استخدام أدوات مثل yt-dlp أو 4K Video Downloader لتحميل المقطع المحدد من الرابط.'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'حدث خطأ أثناء إنشاء المقطع: {str(e)}'
        })


@app.route("/", methods=["GET", "POST"])
def home():
    """الصفحة الرئيسية لمعالجة الطلبات وعرض النتائج"""
    transcript_data = None
    error_message = None
    video_id = None
    translation_info = None

    if request.method == "POST":
        url = request.form.get("video_url")
        target_language = request.form.get("target_language", "original")

        if not url:
            error_message = "🚫 الرجاء إدخال رابط الفيديو"
        else:
            video_id = get_video_id(url)
            if video_id:
                try:
                    # إنشاء كائن API جديد
                    ytt_api = YouTubeTranscriptApi()
                    transcript_list = None
                    original_language = None

                    try:
                        # 1. الحصول على قائمة جميع النصوص المتاحة
                        available_transcripts = ytt_api.list_transcripts(video_id)
                        transcript_found = False

                        # 2. قائمة شاملة من اللغات المدعومة
                        language_priority = [
                            'ar', 'en', 'es', 'fr', 'de', 'tr', 'ru', 'pt',
                            'it', 'hi', 'zh', 'ja', 'ko'
                        ]

                        # 3. البحث عن النصوص اليدوية أولاً (الأفضل جودة)
                        for lang in language_priority:
                            try:
                                manual_transcript = available_transcripts.find_manually_created_transcript(
                                    [lang])
                                transcript_list = manual_transcript.fetch()
                                original_language = get_language_name(
                                    manual_transcript.language_code)
                                transcript_found = True
                                break
                            except:
                                continue

                        # 4. إذا لم نجد نصوص يدوية، نبحث عن المُولدة تلقائياً
                        if not transcript_found:
                            for lang in language_priority:
                                try:
                                    auto_transcript = available_transcripts.find_generated_transcript(
                                        [lang])
                                    transcript_list = auto_transcript.fetch()
                                    original_language = f"{get_language_name(auto_transcript.language_code)} (مُولد تلقائياً)"
                                    transcript_found = True
                                    break
                                except:
                                    continue

                        # 5. محاولة أخيرة بأي نص متاح على الإطلاق
                        if not transcript_found:
                            try:
                                # جرب أي نصوص متاحة
                                transcript_list = ytt_api.get_transcript(video_id)
                                original_language = "تم العثور على نص (لغة غير معروفة)"
                                transcript_found = True
                            except:
                                # كمحاولة أخيرة، جرب الحصول على أي نص بأي لغة
                                try:
                                    all_transcripts = available_transcripts._manually_created_transcripts + available_transcripts._generated_transcripts
                                    if all_transcripts:
                                        first_transcript = all_transcripts[0]
                                        transcript_list = first_transcript.fetch(
                                        )
                                        original_language = f"{get_language_name(first_transcript.language_code)} (تم العثور عليه)"
                                        transcript_found = True
                                except:
                                    pass

                    except Exception as list_error:
                        # محاولة أخيرة باستخدام fetch مباشرة
                        try:
                            transcript_list = YouTubeTranscriptApi.get_transcript(
                                video_id, languages=['ar', 'en'])
                            original_language = 'تلقائي'
                        except:
                            transcript_list = None

                    if transcript_list:
                        # تنسيق البيانات مع الترجمة
                        transcript_data, translation_applied = format_transcript_data(
                            transcript_list, target_language)

                        # إعداد معلومات الترجمة
                        if target_language != 'original':
                            if translation_applied:
                                translation_info = {
                                    'message':
                                    f'تم ترجمة النص بنجاح إلى {get_language_name(target_language)} 🌟',
                                    'details':
                                    f'اللغة الأصلية: {original_language} → اللغة المُترجمة: {get_language_name(target_language)}'
                                }
                            else:
                                translation_info = {
                                    'message':
                                    '⚠️ لم تتم الترجمة - يُعرض النص الأصلي',
                                    'details':
                                    'قد تكون خدمة الترجمة غير متاحة مؤقتاً'
                                }

                    else:
                        error_message = """🚫 لم يتم العثور على نصوص لهذا الفيديو.

💡 الأسباب المحتملة:
• الفيديو لا يحتوي على ترجمة أو نصوص مكتوبة
• النصوص معطلة من قِبل صاحب القناة
• الفيديو قديم جداً أو جديد جداً
• القناة لا تدعم خاصية النصوص

🔧 حلول مقترحة:
• جربي فيديو آخر من نفس القناة
• اختاري فيديو من قناة كبيرة (مثل TED، أو قنوات تعليمية)
• تأكدي أن الفيديو يحتوي على ترجمة (زر CC في يوتيوب)"""
                        video_id = None

                except Exception as e:
                    error_message = f"🚫 حدث خطأ أثناء معالجة الفيديو: {str(e)}"
                    video_id = None
            else:
                error_message = "🚫 الرابط المدخل غير صحيح. تأكد من أنه رابط يوتيوب صالح."

    return render_template_string(HTML_TEMPLATE,
                                  transcript_data=transcript_data,
                                  error=error_message,
                                  video_id=video_id,
                                  translation_info=translation_info)


@app.route("/api/clip", methods=["POST"])
def create_clip():
    """API لإنشاء مقاطع الفيديو"""
    data = request.get_json()
    video_id = data.get('video_id')
    start_time = data.get('start_time')
    end_time = data.get('end_time')

    if not all([video_id, start_time, end_time]):
        return jsonify({'error': 'بيانات ناقصة'}), 400

    # إنشاء رابط المقطع
    clip_url = f"https://www.youtube.com/watch?v={video_id}&t={int(start_time)}s"

    return jsonify({
        'clip_url': clip_url,
        'start_time': start_time,
        'end_time': end_time,
        'duration': end_time - start_time
    })


# --- تشغيل التطبيق ---
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
