# …activate venv…
cd /home/student30/ICT2116-Group30-MedSafe
source venv/bin/activate
python manage.py test accounts.tests.test_config
python manage.py test accounts.tests.test_authentication
python manage.py test accounts.tests.test_security
