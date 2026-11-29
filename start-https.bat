@echo off
rem HTTPS (443-port) rejimida, tarmoqdagi barcha kompyuterlar uchun ishga tushirish.
rem Sertifikat bo'lmasa certs\ papkasida avtomatik yaratiladi.
rem Qo'shimcha argumentlar ham uzatiladi, masalan:  start-https.bat --port 8443
call "%~dp0start.bat" --ssl --host 0.0.0.0 %*
