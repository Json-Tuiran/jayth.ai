# Política de firma del código (Code signing policy)

**Estado actual:** los paquetes de Jayth todavía **no están firmados** con un certificado de código. Cada versión
publica `SHA256SUMS.txt` con la huella SHA-256 de cada archivo para comprobar las descargas (ver
[SECURITY.md](SECURITY.md)). Cuando se active la firma, se aplicará esta política.

## Qué se firmará

- Los instaladores y paquetes de Windows de cada versión publicada en
  [Releases](https://github.com/Json-Tuiran/jayth.ai/releases): el instalador `Jayth-Setup-<versión>-x64.exe` y el
  programa `Jayth.exe` del paquete portátil.
- Solo se firma lo que compila GitHub Actions a partir del código de este repositorio
  ([`.github/workflows/release.yml`](.github/workflows/release.yml)). Nada se compila ni se firma a mano. Las acciones y las
  herramientas de compilación están fijadas a una versión exacta, las pruebas se pasan antes de compilar y la versión solo se
  publica si han compilado todos los sistemas.
- Cada versión firmada la aprueba a mano su responsable antes de firmarse.

## Equipo y funciones

| Función | Personas |
|---|---|
| Autor, colaboradores con permiso de escritura y revisores | [Json-Tuiran](https://github.com/Json-Tuiran) (Ing. Jeison Tuiran) |
| Aprobación de cada firma | [Json-Tuiran](https://github.com/Json-Tuiran) (Ing. Jeison Tuiran) |

Todas las personas del equipo usan autenticación en dos pasos en GitHub y en el servicio de firma.

## Privacidad

Jayth funciona en tu equipo y **no envía telemetría ni datos de uso**. Tus conversaciones, archivos y modelos se quedan en tu equipo.

Por su cuenta, solo se conecta a internet para comprobar si hay versiones nuevas, y se puede desactivar en *Ajustes*:
- de Jayth: consulta la lista de versiones de este repositorio en GitHub;
- de los motores, los modelos y los demás componentes que tienes instalados: consulta el catálogo de este repositorio en GitHub y, para
  los modelos, Hugging Face. Con el modo «automático», que eliges tú, además los descarga.

Todo lo demás ocurre solo cuando el usuario lo pide o lo aprueba:
- descargar los motores (llama.cpp y otros, desde GitHub), los modelos (desde Hugging Face) y los paquetes de Python que necesiten;
- que el agente busque o lea páginas web, use el navegador integrado o descargue archivos;
- usar un modelo en la nube de un proveedor que el propio usuario configure con su clave;
- conectar una cuenta o un conector (Gmail, Notion…) y usarlo;
- enviar comentarios o informes de error (el texto, que el usuario revisa antes, va a un repositorio privado del autor a través de un
  servicio de Cloudflare).

[PRIVACY.md](PRIVACY.md) lo detalla.

Este programa no transfiere ninguna información a otros sistemas de la red salvo en los casos anteriores, que se
producen a petición o con la aprobación del usuario o de la persona que lo instala o lo usa.

---

## English summary

**Code signing policy.** Current status: Jayth packages are **not signed** with a code signing certificate yet. Every
release ships `SHA256SUMS.txt` to verify downloads. Once signing is enabled, this policy applies.

- **What will be signed:** the Windows installer (`Jayth-Setup-<version>-x64.exe`) and `Jayth.exe` inside the portable package
  of each release published on [GitHub Releases](https://github.com/Json-Tuiran/jayth.ai/releases). Binaries are built
  only by GitHub Actions from the source code in this repository
  ([`.github/workflows/release.yml`](.github/workflows/release.yml)); nothing is built or signed manually. Actions and build
  tools are pinned to exact versions, tests run before building, and a release is published only if every platform builds.
- **Team roles:** committers and reviewers: [Json-Tuiran](https://github.com/Json-Tuiran) (Ing. Jeison Tuiran).
  Approvers: [Json-Tuiran](https://github.com/Json-Tuiran) (Ing. Jeison Tuiran). Every signing request is approved
  manually. All team members use multi-factor authentication on GitHub and on the signing service.
- **License:** [GNU GPL-3.0](LICENSE) for all components; no commercial dual-licensing.

**Privacy policy.** Jayth runs on the user's computer and collects no telemetry or usage data. On its own it only checks
for new versions of Jayth (GitHub releases of this repository) and of the installed engines, models and components (this
repository's catalog on GitHub, and Hugging Face); these checks can be turned off in *Settings*. Everything else (downloading
engines and models, web search and browsing by the agent, cloud model providers and accounts connected by the user, sending
feedback) happens only when the user requests or approves it. See [PRIVACY.md](PRIVACY.md). This program will not transfer any information to other networked systems unless specifically
requested by the user or the person installing or operating it, except for the optional update checks described above.
