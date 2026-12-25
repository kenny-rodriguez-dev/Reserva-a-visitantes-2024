# Enviar correo 
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage

import qrcode
from io import BytesIO
# Variables de entorno
import os
from dotenv import load_dotenv

# Cargar las variables desde el archivo .env
load_dotenv()


def generar_codigo_qr(valor):
    # Generar la imagen QR
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(f'{valor}')
    qr.make(fit=True)
    qr_image = qr.make_image(fill_color="black", back_color="white")
    qr_image_buffer = BytesIO()
    # Convertir la imagen QR de PNG a JPG
    qr_image = qr_image.convert('RGB')
    # Guardar la imagen en formato JPG
    qr_image.save(qr_image_buffer, format='JPEG')
    # Obtener los datos de la imagen QR en formato bytes
    qr_image_data = qr_image_buffer.getvalue()

    return qr_image_data

def enviarCorreo(email_to, email_subject, email_body, qr_image_data=None):
    """Envía un correo desde Gmail. Devuelve True si salió y False si no se pudo enviar."""
    usuario = os.getenv("EMAIL")
    clave = os.getenv("PASSWORD_EMAIL")
    # Sin claves no hay cómo enviar, y las cuentas @reserva.test no son correos reales
    if not usuario or not clave or email_to.endswith('.test'):
        return False

    # Crear el mensaje de correo electrónico
    message = MIMEMultipart()
    message['Subject'] = email_subject
    message['From'] = usuario
    message['To'] = email_to

    # Agregar el cuerpo del correo electrónico como HTML
    message.attach(MIMEText(email_body, 'html'))

    # Agregar la imagen del código QR como un adjunto, si la hay
    if qr_image_data:
        qr_image_attachment = MIMEImage(qr_image_data)
        qr_image_attachment.add_header('Content-ID', '<qr_image>')
        qr_image_attachment.add_header('Content-Disposition', 'inline', filename='qr.jpg')
        message.attach(qr_image_attachment)

    try:
        # Espera 10 segundos como máximo: algunos servidores gratuitos bloquean el envío de correos
        with smtplib.SMTP('smtp.gmail.com', 587, timeout=10) as smtp_server:
            smtp_server.starttls()
            smtp_server.login(usuario, clave)
            smtp_server.sendmail(usuario, email_to, message.as_string())
        return True
    except (OSError, smtplib.SMTPException) as error:
        # La visita ya quedó guardada; un correo fallido no debe romper la página
        print(f'No se pudo enviar el correo: {type(error).__name__}')
        return False
