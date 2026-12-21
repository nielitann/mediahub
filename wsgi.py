import sys
import os

base_dir = os.path.dirname(os.path.abspath(__file__))
if base_dir not in sys.path:
    sys.path.insert(0, base_dir)

from app import app as application, init_db

upload_folders = ['slides', 'works', 'vk']
for folder in upload_folders:
    folder_path = os.path.join(application.config['UPLOAD_FOLDER'], folder)
    os.makedirs(folder_path, exist_ok=True)

with application.app_context():
    init_db()