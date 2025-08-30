from flask import Flask, request, jsonify, send_file, render_template_string
from flask_cors import CORS
import os
import uuid
from pathlib import Path
import tempfile
import shutil
from werkzeug.utils import secure_filename

try:
    from moviepy.editor import VideoFileClip
except ImportError:
    print("Error: moviepy not installed. Install it using: pip install moviepy")
    exit(1)

app = Flask(__name__)
CORS(app)

# Configuration
UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'
MAX_FILE_SIZE = 500 * 1024 * 1024  # 500MB
ALLOWED_EXTENSIONS = {'.mp4', '.avi', '.mov', '.mkv', '.wmv', '.flv', '.webm', '.m4v', '.3gp', '.ogv'}

# Create directories
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

def extract_audio(input_file, output_dir, quality='192k'):
    """
    Enhanced version of your extract_audio function with quality control
    """
    try:
        # Validate input file
        if not os.path.exists(input_file):
            raise Exception("Input file not found")
       
        # Validate output directory
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
       
        # Generate output file path
        input_path = Path(input_file)
        output_filename = f"{input_path.stem}.mp3"
        output_file = os.path.join(output_dir, output_filename)
       
        # Extract audio
        with VideoFileClip(input_file) as video:
            if not video.audio:
                raise Exception("No audio track found in video")
            
            video.audio.write_audiofile(
                output_file, 
                codec='mp3', 
                bitrate=quality,
                verbose=False, 
                logger=None
            )
       
        output_size = os.path.getsize(output_file)
        return {
            'success': True,
            'output_file': output_file,
            'output_filename': output_filename,
            'size': output_size
        }
       
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }

def allowed_file(filename):
    """Check if file extension is allowed"""
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS

def cleanup_old_files():
    """Clean up files older than 1 hour"""
    import time
    current_time = time.time()
    
    for folder in [UPLOAD_FOLDER, OUTPUT_FOLDER]:
        for file_path in Path(folder).glob('*'):
            if file_path.is_file():
                file_age = current_time - file_path.stat().st_mtime
                if file_age > 3600:  # 1 hour
                    try:
                        file_path.unlink()
                    except:
                        pass

@app.route('/')
def index():
    """Serve the frontend HTML"""
    # Read the HTML content from your artifact
    html_content = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>CherryMP3 - Video to MP3 Converter</title>
    <!-- Your CSS and HTML content here -->
</head>
<body>
    <!-- Your frontend content -->
</body>
</html>"""
    
    return render_template_string(html_content)

@app.route('/extract', methods=['POST'])
def extract_audio_endpoint():
    """Handle video upload and audio extraction"""
    cleanup_old_files()
    
    if 'video' not in request.files:
        return jsonify({'success': False, 'error': 'No video file uploaded'}), 400
    
    file = request.files['video']
    quality = request.form.get('quality', '192')
    
    if file.filename == '':
        return jsonify({'success': False, 'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'success': False, 'error': 'File type not supported'}), 400
    
    # Check file size
    if request.content_length > MAX_FILE_SIZE:
        return jsonify({'success': False, 'error': 'File too large (max 500MB)'}), 400
    
    try:
        # Generate unique filename
        unique_id = str(uuid.uuid4())
        filename = secure_filename(file.filename)
        upload_path = os.path.join(UPLOAD_FOLDER, f"{unique_id}_{filename}")
        
        # Save uploaded file
        file.save(upload_path)
        
        # Extract audio
        result = extract_audio(upload_path, OUTPUT_FOLDER, f"{quality}k")
        
        # Clean up uploaded video file
        try:
            os.remove(upload_path)
        except:
            pass
        
        if result['success']:
            return jsonify({
                'success': True,
                'filename': result['output_filename'],
                'downloadUrl': f"/download/{result['output_filename']}",
                'size': result['size']
            })
        else:
            return jsonify({'success': False, 'error': result['error']}), 500
            
    except Exception as e:
        # Clean up on error
        try:
            os.remove(upload_path)
        except:
            pass
        
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/download/<filename>')
def download_file(filename):
    """Serve extracted audio files for download"""
    try:
        file_path = os.path.join(OUTPUT_FOLDER, secure_filename(filename))
        
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404
        
        return send_file(
            file_path,
            as_attachment=True,
            download_name=filename,
            mimetype='audio/mpeg'
        )
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/health')
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'uploads_folder': os.path.exists(UPLOAD_FOLDER),
        'outputs_folder': os.path.exists(OUTPUT_FOLDER)
    })

if __name__ == '__main__':
    print("🍒 CherryMP3 Backend Starting...")
    print(f"Upload folder: {os.path.abspath(UPLOAD_FOLDER)}")
    print(f"Output folder: {os.path.abspath(OUTPUT_FOLDER)}")
    print("Frontend will be available at: http://localhost:5000")
    
    app.run(debug=True, host='0.0.0.0', port=5000)