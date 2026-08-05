# Poner la app online

Esta guía deja la app en una URL fija, con los datos guardados en Firebase y el
acceso restringido a las cuentas de Google que vos autorices.

Son tres partes: **la base de datos** (Firebase), **el login** (Google) y **la app**
(Streamlit Cloud). Calculá una hora la primera vez. Todo es gratis y ninguna parte
pide tarjeta de crédito.

Conviene tener a mano el archivo `.streamlit/secrets.toml.example` de este repo: vas
a ir completando esos campos a medida que avanzás. Pegá los valores en un borrador
de texto y al final los cargás todos juntos.

> **Por qué no Firebase Hosting.** Firebase Hosting sirve páginas estáticas y esta
> app necesita un servidor de Python corriendo. Por eso Firebase se usa acá sólo
> como base de datos (Firestore), y de correr la app se encarga Streamlit Cloud.

---

## Parte 1 — La base de datos (Firebase Firestore)

1. Entrá a [console.firebase.google.com](https://console.firebase.google.com) con tu
   cuenta de Google y hacé clic en **Crear un proyecto**.

2. Ponele un nombre (por ejemplo `cheques`). Podés **desactivar Google Analytics**,
   no hace falta. Esperá a que termine de crearse.

3. En el menú de la izquierda, **Compilación → Firestore Database** → botón
   **Crear base de datos**.

4. Elegí **Modo de producción** y la ubicación `southamerica-east1` (São Paulo) o
   la que te ofrezca más cerca. Confirmá.

   > El modo de producción bloquea todo acceso desde afuera por defecto. Está bien:
   > la app no entra como visitante anónimo sino con la clave de servicio del paso
   > siguiente, que pasa por encima de esas reglas.

5. Ahora la clave para que la app pueda escribir. Andá al **engranaje ⚙ (arriba a la
   izquierda) → Configuración del proyecto → pestaña Cuentas de servicio → Generar
   nueva clave privada → Generar clave**.

6. Se te descarga un archivo `.json`. **Guardalo bien y no lo compartas con nadie:**
   quien lo tenga puede leer y borrar toda tu base. Abrilo con el Bloc de notas y
   dejalo abierto, lo vas a necesitar en la Parte 4.

---

## Parte 2 — Subir la app (Streamlit Cloud)

Hacemos esto antes que el login porque necesitás saber la URL de tu app para
configurar Google.

1. Entrá a [share.streamlit.io](https://share.streamlit.io) y hacé
   **Sign in with GitHub**. Autorizá el acceso cuando te lo pida.

2. **Create app → Deploy a public app from a repo** y completá:
   - **Repository**: `fernandodezavalia-jpg/blank-app`
   - **Branch**: `main`
   - **Main file path**: `streamlit_app.py`

3. En **App URL** elegí un nombre; te va a quedar algo como
   `https://cheques-fernando.streamlit.app`. **Anotalo, lo necesitás en la Parte 3.**

4. **Deploy**. Va a tardar unos minutos en instalar todo.

La primera vez va a levantar sin login y con base local — falta configurarla. Eso es
lo que hacen las dos partes que siguen.

---

## Parte 3 — El login con Google

1. Entrá a [console.cloud.google.com](https://console.cloud.google.com) con la misma
   cuenta. Arriba a la izquierda, en el selector de proyecto, **elegí el proyecto de
   Firebase que creaste en la Parte 1** (Firebase crea el proyecto en Google Cloud
   también, así que ya está ahí).

2. Buscá **"Pantalla de consentimiento de OAuth"** en la barra de búsqueda de arriba.
   Configurala:
   - **Tipo de usuario**: Externo → Crear
   - **Nombre de la aplicación**: `Descuento de cheques`
   - **Correo de asistencia** y **datos de contacto**: tu mail
   - Guardá y seguí hasta el final. En **Usuarios de prueba**, agregá tu mail y el de
     cualquiera que vaya a entrar.

   > Mientras la app esté en modo "Prueba" sólo entran los mails que agregues como
   > usuarios de prueba. Para tu caso alcanza y sobra: no hace falta publicarla ni
   > pasar ninguna verificación de Google.

3. Ahora andá a **APIs y servicios → Credenciales → Crear credenciales → ID de
   cliente de OAuth**:
   - **Tipo de aplicación**: Aplicación web
   - **Nombre**: `Cheques Streamlit`
   - En **URIs de redireccionamiento autorizados** → **Agregar URI**, pegá tu URL de
     la Parte 2 con `/oauth2callback` al final:

     ```
     https://TU-APP.streamlit.app/oauth2callback
     ```

     Si además la vas a usar en tu máquina, agregá una segunda:

     ```
     http://localhost:8501/oauth2callback
     ```

4. **Crear**. Te muestra el **ID de cliente** y el **Secreto del cliente**. Copialos a
   tu borrador.

5. Generá una clave para firmar la cookie de sesión. En una terminal:

   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

   Copiá el resultado. Si no tenés Python a mano, sirve cualquier cadena larga y
   aleatoria que inventes.

---

## Parte 4 — Cargar todo en Streamlit

1. Volvé a [share.streamlit.io](https://share.streamlit.io), entrá a tu app y andá a
   **⋮ → Settings → Secrets**.

2. Pegá el contenido de `.streamlit/secrets.toml.example` y reemplazá cada valor por
   los tuyos:

   - **`[auth]`** → `redirect_uri` es tu URL con `/oauth2callback`; `cookie_secret` es
     la cadena del paso 3.5.
   - **`[auth.google]`** → el ID y el secreto de cliente del paso 3.4.
   - **`[acceso]`** → los mails que pueden entrar. Los mismos que cargaste como
     usuarios de prueba en el paso 3.2.
   - **`[firestore]`** → cada campo sale del archivo `.json` de la Parte 1. Son los
     mismos nombres en los dos lados, así que es copiar y pegar uno por uno.

   Para `private_key`, copiá el valor completo del JSON **incluyendo** el
   `-----BEGIN PRIVATE KEY-----`, el `-----END PRIVATE KEY-----` y los `\n` tal como
   aparecen, y ponelo entre comillas triples:

   ```toml
   private_key = """-----BEGIN PRIVATE KEY-----\nMIIE...\n-----END PRIVATE KEY-----\n"""
   ```

3. **Save**. La app se reinicia sola.

Entrá a tu URL: te tiene que pedir iniciar sesión con Google. Después de entrar, en
la pestaña **Configuración**, abajo de todo, tiene que decir
`Almacenamiento: Firestore — colección cheques_app_cheques`. Si dice SQLite, algo
quedó mal en la sección `[firestore]`.

---

## Verificar que quedó bien

- [ ] Al abrir la URL pide login con Google.
- [ ] Con tu cuenta entrás; con una cuenta que no está en `[acceso]`, te rechaza.
- [ ] En **Configuración**, abajo, dice `Almacenamiento: Firestore`.
- [ ] Cargás un cheque, cerrás todo, volvés a entrar y el cheque sigue ahí.
- [ ] En la consola de Firebase → Firestore Database ves la colección
      `cheques_app_cheques` con tus cheques adentro.

---

## Preguntas que van a aparecer

**¿Cuánto cuesta?** Nada. El plan gratis de Firestore da 50.000 lecturas y 20.000
escrituras por día — cargando cheques a mano no te acercás ni de lejos. Streamlit
Community Cloud es gratis para apps públicas.

**¿La app se duerme?** Streamlit Cloud duerme las apps que nadie usa por varios días;
al entrar, tarda unos segundos en despertar. **Tus datos no se tocan**, están en
Firestore. Eso es precisamente lo que arregla esta configuración.

**¿Mi contador ve mis cheques?** Sí, si agregás su mail en `[acceso]`. Todas las
cuentas autorizadas comparten la misma cartera, que es la idea. Si en algún momento
querés carteras separadas por persona, avisá y lo cambio.

**¿Cómo hago backup?** Desde la pestaña **Cartera**, botón **Exportar a CSV**.
Firestore además guarda todo replicado en Google, así que el riesgo real es que
borres algo por error, no que se pierda.

**¿Puedo seguir usándola en mi máquina?** Sí. Sin configurar nada, corre con SQLite
local y sin login. Si querés que en local también use Firestore, copiá
`.streamlit/secrets.toml.example` a `.streamlit/secrets.toml` y completalo — ese
archivo está en `.gitignore` y no se sube nunca.

**Me equivoqué en un valor.** Editá los Secrets y guardá; la app se reinicia sola. No
se pierde nada de lo cargado.
