# Arquitectura de Autenticación: Keycloak, OpenID Connect y Google Identity Brokering

## 1. Conceptos Fundamentales

* **Realm (`semillero-realm`):** Espacio de aislamiento lógico (*tenant*) dentro de Keycloak que encapsula sus propios usuarios, roles, clientes y proveedores de identidad, manteniendo separado el dominio de negocio respecto al realm administrativo `master`.
* **OAuth 2.0 vs. OpenID Connect (OIDC):**
  * **OAuth 2.0** es un marco de autorización delegada que permite a una aplicación obtener acceso limitado a recursos mediante un *Access Token*.
  * **OpenID Connect (OIDC)** es una capa de identidad construida sobre OAuth 2.0 (`scope=openid`) que añade autenticación verificable mediante un **ID Token** en formato **JWT** (*JSON Web Token*) firmado digitalmente por Keycloak, junto con el endpoint estándar `/userinfo`.
* **Identity Brokering (Federación con Google):** Keycloak actúa como intermediario (*broker*) entre la aplicación cliente y Google. Cuando el usuario selecciona iniciar sesión con Google, Keycloak delega la verificación de credenciales a Google mediante OIDC, recibe los *claims* del perfil, provisiona o vincula automáticamente el usuario en su base interna y emite sus propios tokens hacia la aplicación cliente.

## 2. Flujo Authorization Code (Cliente Confidencial)

La aplicación `dummy-app` está registrada como un **cliente confidencial** (*Client authentication: On*), dado que se ejecuta en un servidor backend (Flask) capaz de resguardar su `client_secret`:

1. **Solicitud de inicio de sesión:** El usuario accede a `http://localhost:3000/login` y Flask redirige el navegador al *Authorization Endpoint* de Keycloak (`/realms/semillero-realm/protocol/openid-connect/auth`) enviando `client_id`, `redirect_uri`, `response_type=code`, `scope=openid profile email` y un parámetro `state` anti-CSRF.
2. **Autenticación y federación:** En la pantalla de Keycloak, el usuario elige **Google**, completa el consentimiento en Google y regresa al *broker endpoint* de Keycloak (`/broker/google/endpoint`).
3. **Retorno del código de autorización:** Keycloak redirige el navegador a `http://localhost:3000/callback?code=<AUTH_CODE>&state=<STATE>`.
4. **Intercambio back-channel de tokens:** El backend de Flask realiza una petición `POST` directa al *Token Endpoint* (`/protocol/openid-connect/token`) autenticándose con `client_id` y `client_secret` para canjear el `code` por el **Access Token**, **Refresh Token** e **ID Token**.
5. **Extracción de claims y sesión:** Flask valida el token, obtiene los atributos del usuario (`name`, `email`, `sub`) y renderiza la vista protegida (`Hola Mundo, <usuario>`).
