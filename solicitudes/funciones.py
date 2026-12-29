# Para enviar correos
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage

import qrcode
from io import BytesIO
# Para leer las claves
import os
from dotenv import load_dotenv

# Lee las claves del archivo .env
load_dotenv()


# Crea la imagen del código QR
def generar_codigo_qr(valor):
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(f'{valor}')
    qr.make(fit=True)
    qr_image = qr.make_image(fill_color="black", back_color="white")
    qr_image_buffer = BytesIO()
    # La pasa a JPG
    qr_image = qr_image.convert('RGB')
    qr_image.save(qr_image_buffer, format='JPEG')
    # La devuelve sin guardarla en un archivo
    qr_image_data = qr_image_buffer.getvalue()

    return qr_image_data

# Envía un correo desde Gmail. Devuelve True si se envió y False si no se pudo
def enviarCorreo(email_to, email_subject, email_body, qr_image_data=None):
    usuario = os.getenv("EMAIL")
    clave = os.getenv("PASSWORD_EMAIL")
    # Sin claves no se puede enviar. Los correos .test son de prueba y no existen
    if not usuario or not clave or email_to.endswith('.test'):
        return False

    # Arma el correo
    message = MIMEMultipart()
    message['Subject'] = email_subject
    message['From'] = usuario
    message['To'] = email_to

    # Texto del correo
    message.attach(MIMEText(email_body, 'html'))

    # Agrega el código QR, si hay uno
    if qr_image_data:
        qr_image_attachment = MIMEImage(qr_image_data)
        qr_image_attachment.add_header('Content-ID', '<qr_image>')
        qr_image_attachment.add_header('Content-Disposition', 'inline', filename='qr.jpg')
        message.attach(qr_image_attachment)

    try:
        # Espera 10 segundos como máximo, porque algunos servidores gratis no dejan enviar correos
        with smtplib.SMTP('smtp.gmail.com', 587, timeout=10) as smtp_server:
            smtp_server.starttls()
            smtp_server.login(usuario, clave)
            smtp_server.sendmail(usuario, email_to, message.as_string())
        return True
    except (OSError, smtplib.SMTPException) as error:
        # La visita ya se guardó, así que la página sigue aunque falle el correo
        print(f'No se pudo enviar el correo: {type(error).__name__}')
        return False
