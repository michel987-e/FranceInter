import os
import json
import requests
from flask import Flask, request, render_template, redirect, url_for
from azure.cognitiveservices.vision.computervision import ComputerVisionClient
from msrest.authentication import CognitiveServicesCredentials
from azure.cognitiveservices.speech import SpeechConfig, SpeechSynthesizer, AudioConfig
import platform
import subprocess
app = Flask(__name__)

AUDIO_DIR = 'audio/'
IMAGE_DIR = 'images/'
CONFIG_FILE = 'config.json'

os.makedirs(AUDIO_DIR, exist_ok=True)
os.makedirs(IMAGE_DIR, exist_ok=True)

def analyze_image(image_path):
    try:
        endpoint = os.environ["VISION_ENDPOINT"]
        key = os.environ["VISION_KEY"]
    except KeyError:
        return "Missing environment variable 'VISION_ENDPOINT' or 'VISION_KEY'"

    client = ComputerVisionClient(
        endpoint=endpoint,
        credentials=CognitiveServicesCredentials(key)
    )
    visual_features = ["Faces"]

    with open(image_path, "rb") as image_stream:
        result = client.analyze_image_in_stream(image_stream, visual_features=visual_features)

    face_count = len(result.faces)
    return face_count

def msgAudio(language):
    try:
        speech_key = os.environ["SPEECH_KEY"]
        speech_region = os.environ["SPEECH_REGION"]
    except KeyError:
        return "Missing environment variable 'SPEECH_KEY' or 'SPEECH_REGION'"

    speech_config = SpeechConfig(subscription=speech_key, region=speech_region)
    audio_filename = f'{AUDIO_DIR}message_{language}.wav'
    audio_output = AudioConfig(filename=audio_filename)
    synthesizer = SpeechSynthesizer(speech_config=speech_config, audio_config=audio_output)
    synthesizer.speak_text(f"Veuillez respecter la distanciation sociale. Merci.")

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/set_max_people', methods=['POST'])
def maxPeople():
    max_people = request.form['max_people']
    config = {'max_people': max_people}
    with open(CONFIG_FILE, 'w') as config_file:
        json.dump(config, config_file)
    return redirect(url_for('message_audio'))
@app.route('/audio')
def message_audio():
    return render_template('message_audio.html')

@app.route('/message', methods=['POST'])
def message():
    message = request.form['message']
    with open(CONFIG_FILE, 'r') as config_file:
        config = json.load(config_file)
        max_people = config.get('max_people', 0)
    message = message.replace('x', str(max_people))

    try:
        speech_key = os.environ["SPEECH_KEY"]
        speech_region = os.environ["SPEECH_REGION"]
        translator_key = os.environ["TRANSLATOR_KEY"]
        translator_endpoint = os.environ["TRANSLATOR_ENDPOINT"]
        translator_location = os.environ["TRANSLATOR_LOCATION"]
    except KeyError:
        return "Missing environment variable 'SPEECH_KEY', 'SPEECH_REGION', 'TRANSLATOR_KEY', 'TRANSLATOR_ENDPOINT' or 'TRANSLATOR_LOCATION'"

    path = '/translate?api-version=3.0'
    params = '&to=en'
    constructed_url = translator_endpoint + path + params
    headers = {
        'Ocp-Apim-Subscription-Key': translator_key,
        'Ocp-Apim-Subscription-Region': translator_location,
        'Content-type': 'application/json'
    }
    body = [{
        'text': message
    }]
    response = requests.post(constructed_url, headers=headers, json=body)
    translation_result = response.json()
    translated_message = translation_result[0]['translations'][0]['text']
    speech_config_fr = SpeechConfig(subscription=speech_key, region=speech_region)
    speech_config_fr.speech_synthesis_language = 'fr-FR'
    audio_filename_fr = f'{AUDIO_DIR}message_fr.wav'
    audio_output_fr = AudioConfig(filename=audio_filename_fr)
    synthesizer_fr = SpeechSynthesizer(speech_config=speech_config_fr, audio_config=audio_output_fr)
    synthesizer_fr.speak_text(message)
    speech_config_en = SpeechConfig(subscription=speech_key, region=speech_region)
    speech_config_en.speech_synthesis_language = 'en-US'
    audio_filename_en = f'{AUDIO_DIR}message_en.wav'
    audio_output_en = AudioConfig(filename=audio_filename_en)
    synthesizer_en = SpeechSynthesizer(speech_config=speech_config_en, audio_config=audio_output_en)
    synthesizer_en.speak_text(translated_message)

    return redirect(url_for('image'))

@app.route('/image')
def upload_image():
    return render_template('image.html')



@app.route('/image', methods=['POST'])
def process_image():
    image_file = request.files['image']
    image_path = os.path.join(IMAGE_DIR, image_file.filename)
    image_file.save(image_path)

    with open(CONFIG_FILE, 'r') as config_file:
        config = json.load(config_file)
        max_people = config.get('max_people', 0)

    face_count = analyze_image(image_path)
    max_people_int = int(max_people)

    if face_count <= max_people_int:
        return "Distanciation sociale respectée."
    else:
        if platform.system() == "Windows":
            import winsound
            winsound.PlaySound(f'{AUDIO_DIR}message_fr.wav', winsound.SND_FILENAME)
            winsound.PlaySound(f'{AUDIO_DIR}message_en.wav', winsound.SND_FILENAME)
        else:
            subprocess.call(['aplay', f'{AUDIO_DIR}message_fr.wav'])
            subprocess.call(['aplay', f'{AUDIO_DIR}message_en.wav'])
        return "Distanciation sociale non respectée. Messages audio diffusés."

if __name__ == '__main__':
    app.run(debug=True)
