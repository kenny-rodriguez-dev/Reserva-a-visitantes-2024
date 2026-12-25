# Reserva a visitantes

Aplicación web para agendar visitas a una institución y registrar la entrada con un código QR. La hice con Django y PostgreSQL, y usa una cámara ESP32-CAM para leer el QR en la puerta.

## Demo en línea

**https://reserva-a-visitantes-2024.onrender.com**

La primera carga puede tardar alrededor de un minuto, porque el servidor gratuito se apaga cuando nadie lo usa.

En la pantalla de inicio hay un botón por cada cuenta de prueba. Todas usan la contraseña `Demo2026!`:

| Rol | Correo | Qué puedes hacer |
| --- | --- | --- |
| Visitante | `visitante@reserva.test` | Pedir una visita y ver su código QR |
| Funcionario | `funcionario@reserva.test` | Aprobar o rechazar solicitudes y agendar visitas |
| Guardia | `guardia@reserva.test` | Registrar la entrada y ver el historial |
| Administrador | `admin@reserva.test` | Gestionar funcionarios, cargos y horarios |

Los datos son inventados y vuelven a su estado inicial cada vez que el servidor se reinicia.

### Para probar todo el recorrido

1. Entra como **Visitante**, elige a Lucía Andrade, una fecha y un horario, y agenda la visita.
2. Entra como **Funcionario** y aprueba la solicitud.
3. Vuelve a entrar como **Visitante**, abre **Solicitudes**, presiona **Ver QR** y copia el código.
4. Entra como **Guardia**, abre **Escáner** y pega el código. La visita aparece en **Registro de visitas**.

En la demo no salen correos, porque el plan gratuito de Render bloquea ese envío. Por eso el QR también se ve en la pantalla.

---

## Funciones principales

* **Roles y permisos:** cada usuario ve y cambia solo lo que le corresponde.
* **Agenda:** el calendario muestra los días y horarios libres de cada funcionario, y no deja repetir un turno ocupado.
* **Códigos QR:** cada visita tiene un código único que sirve una sola vez.
* **Correos:** el visitante recibe la respuesta a su solicitud y su QR.
* **Lector ESP32-CAM:** la cámara lee el QR y avisa al sistema para registrar la entrada.
* **Validación de cédula ecuatoriana** al registrar personas.

## Tecnologías

* **Backend:** Python y Django 4.2
* **Base de datos:** PostgreSQL
* **Frontend:** HTML, CSS (AdminLTE) y JavaScript
* **Hardware:** ESP32-CAM, programada con Arduino
* **Publicación:** Render y Neon

---

## Cómo ejecutarlo en tu computadora

Necesitas Python 3.10 o más reciente y PostgreSQL.

1. Clona el repositorio e instala las librerías:

   ```bash
   git clone https://github.com/kenny-rodriguez-dev/Reserva-a-visitantes-2024.git
   cd Reserva-a-visitantes-2024
   pip install -r libreria.txt
   ```

2. Crea una base de datos vacía en PostgreSQL.

3. Crea un archivo `.env` junto a `manage.py`:

   ```
   DEBUG=True
   MODO_DEMO=True
   SECRET_KEY=una_clave_larga_y_aleatoria
   DATABASE_URL=postgres://usuario:contraseña@localhost:5432/nombre_de_la_base
   ```

   Para generar la clave: `python -c "import secrets; print(secrets.token_urlsafe(50))"`

4. Crea las tablas, carga los datos de prueba y enciende el servidor:

   ```bash
   python manage.py migrate
   python manage.py datos_demo
   python manage.py runserver
   ```

5. Abre http://127.0.0.1:8000 y entra con una cuenta de prueba.

> `datos_demo` borra todo lo que haya en la base antes de cargar los datos. Por seguridad solo funciona con `MODO_DEMO=True`.

Para correr las pruebas: `python manage.py test`

---

## Configuración opcional

### Usarlo con datos propios

Quita `MODO_DEMO` del archivo `.env` y crea tu administrador con `python manage.py createsuperuser`. Después inicia sesión y abre una sola vez http://127.0.0.1:8000/registroRoles/ para crear los roles.

### Correos

Crea otro archivo `.env` dentro de la carpeta `solicitudes`:

```
EMAIL=tu_correo@gmail.com
PASSWORD_EMAIL=tu_contraseña_de_aplicación
```

Tiene que ser una contraseña de aplicación de Google, no la de tu cuenta.

### Cámara ESP32-CAM

1. Crea `sketch_dec18a/arduino_secrets.h` con los datos de tu wifi:

   ```cpp
   #define SECRET_SSID "nombre_de_tu_red"
   #define SECRET_PASS "contraseña_de_tu_red"
   ```

2. En `sketch_dec18a.ino`, busca `http.begin` y cambia la dirección por la de tu computadora. Luego carga el programa en la cámara desde el IDE de Arduino.
3. Agrega la dirección de la cámara al `.env` principal, por ejemplo `ESCANER_URL=http://192.168.1.18`. Así aparece el botón para abrirla en la pantalla **Escáner**.
4. Enciende el servidor con `python manage.py runserver 0.0.0.0:8000` para que la cámara lo encuentre en tu red.

---

## Autor

**Kenny Rodríguez** · [LinkedIn](https://www.linkedin.com/in/kennyrodriguezm/) · [GitHub](https://github.com/kenny-rodriguez-dev)
