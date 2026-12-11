# ZEN API

## General Overview

ZEN API is an interface to connect a running ZEN application with an external process, possibly running on another machine.
This includes both extracting information (**monitoring APIs**) and actively taking control (**controlling APIs**).
ZEN API may potentially expose any functionality of ZEN products with the exception of controlling the UI.

ZEN API is a foundation for third parties to integrate our products and automate their processes.
It opens a possibility to create applications, UIs or workflows, based on ZEN's SW/HW capabilities and data​.

> **IMPORTANT**: The core idea of ZEN API is to control the Imaging System **from the outside** using an external client.

![ZEN API Introduction](./images/zenapi_general1.png)

> **IMPORTANT**: Note that **ZEN API is not replacement for ZEN-internal Scripting based on IronPython** (control from the Inside). Both exist and have their purpose and characteristics.

## Supported ZEN and ZEN core Versions

- :arrow_right:ZEN API is supported by ZEN (blue) and ZEN core starting with version starting with 3.11 (or better).
- :arrow_right:Not all API methods will work for every system or software version
- :arrow_right: ZEN API supports Light Microscopy Systems (LM). (Older version also have some support for Electron Microscopes (EM) but not all functions are available for both.)

### Documentation

| ZEN API Python Package | ZEN Versions  | Documentation                                                         |
| :--------------------: | :-----------: | --------------------------------------------------------------------- |
|   zen_api-2025.10.1    |   ZEN 3.13    | [Archived package](./python_packages/zen_api-2025.10.1/)              |
|    zen_api-2026.5.1    |   ZEN 3.14    | [2026.5.1](https://zeiss-microscopy.github.io/OAD/zenapi/2026.5.1/)   |
|    zen_api-2026.7.1    | ZEN core 3.14 | [2026.7.1](https://zeiss-microscopy.github.io/OAD/zenapi/2026.7.1/)   |
|   zen_api-2026.11.1    |   ZEN 3.15    | [2026.11.1](https://zeiss-microscopy.github.io/OAD/zenapi/2026.11.1/) |
|  zen_api_utils-0.2.0   | API-dependent | [0.2.0](https://zeiss-microscopy.github.io/OAD/zen_api_utils/0.2.0/)  |
|  zen_api_utils-0.3.0   | API-dependent | [0.3.0](https://zeiss-microscopy.github.io/OAD/zen_api_utils/0.3.0/)  |

Utility `0.3.0` integrates adapted SmartMic control, focus and CD7 helpers while
retaining existing general helper defaults. See the [utility guide](zen_api_utils/README.md)
and [grouped example catalog](python_examples/README.md). Direct CZEXP XML
editing is a separate, explicitly opted-in, unsupported
[experimental package](zen_api_utils_experimental/README.md).

The documentation workflow defaults to API `2026.11.1`, `2026.7.1`, and `2026.5.1`,
and the independently versioned `zen_api_utils` package in `zen_api_utils/`.
It builds the utility wheel and source distribution once per workflow run, then
tests that same utility wheel against each selected API wheel on Python 3.12
through 3.15 before publishing. Selected versions must use unpadded `YYYY.M.PATCH` names,
have matching package and proto inputs, and satisfy the utility's declared API
dependency range. The historical `2025.10.1` package is outside that range and
is not included in the published API sites.

API and utility documentation are published separately:

- Existing API URLs above remain unchanged. Each API site has an API version
  dropdown, populated by the selected API versions.
- [Utility documentation](https://zeiss-microscopy.github.io/OAD/zen_api_utils/)
  has its own version dropdown, with snapshots at
  `https://zeiss-microscopy.github.io/OAD/zen_api_utils/<utility-version>/`.
  The utility version comes from its own committed `pyproject.toml`.
- Navigation links connect the sites; an API snapshot no longer embeds a fixed
  utility reference. Package versions do not need to match.

To update documentation, commit and push changes to a configured workflow branch,
or run **Deploy ZEN API docs and build packages** manually from the desired source
revision. A manual run can select API versions through `versions`; it always
builds the utility version from that checkout's TOML. Selecting a version number
does not retrieve historical utility source. GitHub Pages must use
**Settings > Pages > Source: GitHub Actions**.

Pull requests targeting `master` with package, proto, utility, or workflow-tooling
changes run package builds, the utility compatibility matrix, tooling tests, and
strict builds of the separate API and utility documentation sites. PR validation
has read-only repository permissions and never deploys Pages, updates utility
history, or publishes releases. PR runs use separate concurrency groups so they
do not block production deployments. Artifact visibility against the live
Actions service is verified only during deployment; PR tests simulate delays.

The workflow also tests grouped examples offline in a headless Python 3.12
environment with their separate GUI/image-analysis dependencies. That job uses
API `2026.11.1` for the complete example feature set; the core compatibility matrix
still covers every selected API on Python 3.12-3.15. Example-only, packaging-helper
and experimental-package changes trigger PR validation too.

The manual `build_experimental` checkbox defaults to false. When selected, the
workflow validates reciprocal base/editor dependencies, builds the editor wheel
and sdist, tests the actual wheel with each selected API/Python pair, and uploads
`zen_api_utils_experimental-<version>-python-package`. It does not publish that
package to a GitHub Release or PyPI. Neither normal utility builds nor the `all`
extra install the editor. Validate integration branches through a pull request
targeting `master`; PR validation never deploys Pages or publishes releases.
Production package publication remains master-only. Manual documentation runs
retain their existing deployment behavior.

The workflow uploads separate API and utility package artifacts and separate
documentation artifacts (`zen_api-mkdocs-sites` and
`zen_api_utils-<utility-version>-mkdocs-site`). One Pages deployment includes both
sites because they share the repository's Pages host.

Package builds run in the CI runner's temporary directories. The workflow does
not commit generated wheels or source distributions into the repository's
`dist` directories. For utilities `0.3.0`, download the wheel and source
distribution from the [GitHub Release assets](https://github.com/zeiss-microscopy/OAD/releases/tag/zen-api-utils-v0.3.0),
or use the `zen_api_utils-0.3.0-python-package` artifact from a successful run.
Selected distributions are also committed explicitly: [utility distributions](zen_api_utils/dist/)
include the exact published `0.3.0` wheel and source archive, and
[experimental distributions](zen_api_utils_experimental/dist/) include the
locally built `0.1.0` wheel and source archive. These are maintained snapshots,
not an automatically updated package index; CI does not refresh them.
Committing the experimental package does not enable it in ordinary installations.

Pages artifact names include the run ID and attempt number to avoid collisions
on reruns. Before deployment, the workflow uses `@actions/artifact`'s
`DefaultArtifactClient.listArtifacts()`, the same discovery API used by
`actions/deploy-pages`, rather than the separate GitHub REST listing. It polls up to
12 times, five seconds apart, for the exact uploaded artifact ID and name.
Missing artifacts time out explicitly; duplicate or invalid artifacts and API
errors fail the step instead of reporting a successful deployment.

The workflow's npm dependencies are maintained in
[package.json](../.github/scripts/package.json) and its
[lockfile](../.github/scripts/package-lock.json). A scoped override selects
patched Glob 14 for `archiver-utils`, whose original Glob 10 dependency blocks
Dependabot's Glob/Minimatch security updates. Keep the current artifact client;
do not accept an audit fix that downgrades it to an older major version.
After dependency changes, run `npm ci --prefix .github/scripts --ignore-scripts`
and `node --test .github/scripts/tests/test_artifact_client.cjs` from the
repository root.

Previously published utility snapshots are restored from the
`zen-api-utils-docs-history` branch before building. After deployment, the workflow
updates that branch so later API or utility updates retain older utility versions.
Do not delete or edit the history branch manually. The workflow token needs
permission to write it; branch protection/rulesets must permit this workflow.
The branch is storage, not a second Pages deployment source.
On the first deployment, only the checked-in utility version is available.
Rebuilding a utility version replaces that snapshot; the utility landing page
points to the highest published utility version. API deployment includes only
the selected API versions, with the first selected version as its default.

Both release controls are opt-in when manually running the documentation workflow:
`publish_releases` uploads API distributions, while `publish_utils_release` uploads
the tested utility distributions under `zen-api-utils-v<utility-version>` (for
example, `zen-api-utils-v0.3.0`). The utility version comes from its own
`pyproject.toml`, independently of the selected API versions. Both controls
default to false; successful runs still retain distributions as workflow artifacts
without publishing releases. Release publication requires successful compatibility
tests and documentation deployment. This workflow publishes GitHub Releases,
not PyPI packages.

Release publication preserves existing published releases and their assets,
whether immutable or mutable; it does not overwrite or retarget them. If a
matching draft exists, publication stops before making changes and reports an
actionable error. Inspect that draft's earlier publication error rather than
repeatedly retrying it. GitHub permanently reserves tags used by immutable
releases: deleting a draft or tag does not make such a tag reusable. A blocked
tag requires an unused release tag (or a new package version). Documentation-only
runs should leave both release controls disabled.

To publish the new utilities, merge the changes first, then manually run with
**Branch: master**, `versions: 2026.11.1`, `publish_utils_release` enabled,
`publish_releases` disabled, and an empty `release_suffix`. This creates
`zen-api-utils-v0.3.0` from the exact tested master commit. Existing `0.2.0`
releases are immutable history and must not be overwritten with changed code.
Enable `publish_releases` separately only when an API release is actually needed.
Existing drafts and published releases are not changed.
Publishing from any other branch is rejected. Publication is not automatic on merge.
The suffix applies to all selected releases, so select only versions that need
publication rather than recreating historical releases.

Existing API releases are retained: canonical API versions `2026.5.1` and
`2026.7.1` reuse their historical `v2026.05.1` and `v2026.07.1` tags rather than
creating duplicate releases. Other API versions use `v<canonical-version>` tags.

The historical `v2026.11.1-r1` and `zen-api-utils-v0.2.0-r1` releases already
exist. Do not retry publication using those tags or use a tag suffix to distribute
changed utilities under version `0.2.0`. Local historical distribution files are
retained; build fresh versioned outputs rather than reusing them.

### Local utility builds and tests

From the `ZEN-API` directory, with a matching API installed:

```powershell
python -m pip install ".\zen_api_utils[dev]" build twine packaging pyyaml
.\zen_api_utils\build_package.ps1
# Explicit opt-in; unsupported XML editing:
.\zen_api_utils\build_package.ps1 -IncludeExperimental
python -m pytest zen_api_utils/tests packaging/tests
```

Selected distributions are built and checked before copying fresh outputs into their own
`dist` directories. The local builder never runs microscope operations, installs
the API, or publishes packages. Building the experimental distribution does not
install it or run its tests. To test it, follow the explicit
[installation instructions](zen_api_utils_experimental/README.md), then run
`python -m pytest zen_api_utils_experimental/tests`.
See the [example test instructions](python_examples/README.md#offline-checks)
for the separate headless example suite.

API reference exports are also bundled in each versioned Python package's
`docs` directory. For example, see the [2026.11.1 documentation](python_packages/zen_api-2026.11.1/docs/)
and its [PDF reference](python_packages/zen_api-2026.11.1/docs/ZEN_API_Documentation_2026.11.1.pdf).

### ZEN API - Examples

The repository contains experimental Python examples showing how to use ZEN API
within Python scripts. Feel free to use them **at your own risk**.

> [!IMPORTANT]
> Not all Python examples work with every version of ZEN and ZEN API. Check the documentation for your specific versions before running an example.

ZEN running an acquisition while the PixelStream is processed by a Python client.
See [zenapi_streaming.py](./python_examples/streaming/zenapi_streaming.py).

![ZEN API - Online Processing](./images/zenapi_online_process.gif)

ZEN running a simple "guided acquisition" where the overview image is analyzed
using Python. Subsequently, all found objects are acquired automatically.
See [zenapi_guidedacq.py](./python_examples/acquisition/zenapi_guidedacq.py).

> Note: More examples and their setup instructions are in the [Python example catalog](python_examples/README.md).

![ZEN API - Guided Acquisition](./images/zenapi_guidedacq.gif)

### ZEN API and Internal Scripting

Zen already offers the option to automate workflows by using the ZEN internal scripting, which is using IronPython as a programming language. This allows to easily integrate a lot of ZEN functionality since it is based on .NET and written in C#.

<img src=./images/oad_script_editor.png alt="ZEN - Internal Script Editor" width=100%>

- when using the ZEN internal scripting one has access to basically most of the ZEN internal functionality
- since it is using IronPython it does not allow to import CPython based libraries like NumPy etc.

> **IMPORTANT**: The core idea of Internal IronPython Scripting is to create scripts where ZEN is the **master application**. It controls the workflow from within the ZEN Client.

This is in contrast to using ZEN API, which allows you to control from the "outside". There can be situations where both approaches will work to fulfill the requirements and there are no strict rules, when to use Internal Scripting vs. ZEN API but a few general rules.

- if one really needs to control ZEN from the outside using Python (and other languages): :arrow_right: Use ZEN API
- no need to control from an external master application or no need to use external python functions: :arrow_right: Use Internal Scripting Scripting
- one really likes using an IDEs like PyCharm, VScode etc. and the need to use normal Python libraries (NumPy etc.) and ZEN API offers the function you need: :arrow_right: Use ZEN API

Remark: As of right now Internal Scripting offers a lot more functionality, which is not directly available via ZEN API (yet). For example all the ZEN internal image processing and image analysis function are not integrated into ZEN API

## Key Features

In its core, ZEN API is a programming interface that overs various method to control the imaging system from the outside.To give a brief overview here some highlights:

- **Managing ZEN Experiments and Acquisition**
  - Check available experiments
  - Loading, Cloning, XML-Export and Saving of an experiment
  - Acquire a SNAP
  - Start and Stop Live Acquisition and Continuous Mode
  - Monitor, Start and Stop Experiments
- **Move XY Stage and Focus**
- **Run Software Autofocus**
- **Modify Experiments**
  - Modify TileRegions and Positions
  - Modify the Z-Stack parameters
  - (De-)Activate and Tracks & Channels
- **Create PixelStream (to be read in Python as array etc.)**
- **Execute ZEN core jobs**

:point_right: Please feel free to use the github issues directly to request new ideas [here](https://github.com/zeiss-microscopy/OAD/issues).

### ZEN Interfaces - ZEN API

<img src=./images/ZEN_Interfaces-zenapi_only.png alt="ZEN - Interface ZEN API" width=60%>

### ZEN API - gRPC

<img src=./images/zenapi_grpc.png alt="ZEN API Gateway - gRPC" width=60%>

---

#### Flow: From C# Interfaces to Python Files

##### 1. ZEN API Interfaces in .NET

- The ZEN API is initially designed and implemented in **C#**, where the core functionality and interfaces are defined.
- These interfaces specify the services and methods that the API provides, including the input and output data structures.

##### 2. Generating `.proto` Files

- The C# interfaces are translated into **Protocol Buffer (`.proto`) files**.
- These `.proto` files serve as a language-neutral contract, describing:
  - The API services.
  - The methods (e.g., RPC calls).
  - The data structures (messages) used for communication.
- This step ensures that the API can be used across multiple programming languages.

##### 3. Compiling `.proto` Files with gRPC

- The `.proto` files are compiled using the **gRPC compiler (`protoc`)**.
- The `protoc` compiler generates client and server code in various programming languages, including Python, C++, Java, etc.
- For Python, the compiler generates:
  - A Python module containing the gRPC client stubs.
  - Classes for the defined services and messages.

##### 4. Creating Python Files

- The generated Python files act as the **client-side interface** for interacting with the ZEN API.
- These files include:
  - Methods for calling the API services.
  - Data structures for sending and receiving messages.
- Developers can then import these Python files into their custom applications to interact with the ZEN API.

## Installation of ZEN API Gateway

The _ZEN API Gateway_ that is required when using ZEN API. It can be easily installed using the official ZEISS Microscopy Installer Application (ZMI): [Download for ZEISS Microscopy Installer](https://zeiss-microscopy-installer.azureedge.net/public/latest/ZeissMicroscopyInstaller.msi)

<img src=./images/zenapi_ZMI_installer.png alt="ZMI - ZEN API Installation" width=100%>

- The installation of the protofiles (*.proto) describing the available API methods is optional
  - if selected, the `*.proto` files will be stored in `C:\Users\Public\Documents\Carl Zeiss\ZEN API Proto Files`
  - the provided Python examples will also work with those `*.proto` files
- When _ZEN API Gateway_ is being installed, the installer creates certificates and the control token in case they are missing.
- If certificates or the control token already exist, they are not overwritten (i.e. they are re-used).

**Run _ZEN API Gateway_**

- _ZEN API Gateway_ will be automatically run with start of ZEN (core).
- _ZEN API Gateway_ can be also run as standalone App from start menu.

One can copy the global control token to clipboard or generate a new one from the system tray icon of _ZEN API Gateway_ (see the screenshot below). Additionally, the control token can be read from file located at _C:\ProgramData\Carl Zeiss\ZEN APIGateway\GlobalControlToken.txt_.

More info about global control token can be found [here](#global-api-control-token).

![ZEN API - Copy GlobalControl Token](./images/zenapi_copy_token2.png)

### What is the ZEN API gateway?

The ZEN API Gateway is a separate application that is required when using ZEN API. It fulfills multiple purposes.

- serve as single point of contact for ZEN API clients. Otherwise they would need to connect to every Api provider separately, which would require to know the internal architecture of different processes in a Zeiss Microscope software setup and also know exactly which of those applications is implementing which API.

To avoid this, the gateway

- aggregates the api description (gRPC reflection)
- aggregates the api documentation (might render it as web pages)
- care about cross cutting concerns (so that Api providing applications don't have to do it)
  - access management (authentication + authorization)
  - control management (if/when a client may control the system, esp. also with multiple connected clients)

Technically, it

- comes with a small, optional UI component when running on Windows (system tray icon with context menu and configurable notifications, primarily helpful while debugging and testing)
- shows a tool tip with program version, configured host and port as well as a list of connected API providers
- makes some basic commands available via a context menu.
  - generate token (prototype for simple authentication)
  - shutdown
- can show notifications, e.g. when a new API providing application is registered
- will define a small set of apis on its own to manage and configure itself
- is independent from any other application
- does not have to run on the same machine as Zen, but can run anywhere on the local network
- will run with TLS by default
  - to allow https by default, the gateway will generate self-signed certificates automatically if no certificates are configured
  - a custom root certificate can either be installed on the machine or instead be configured explicitly
- can only be started once :arrow_right: allows ZEN applications to start it to ensure it is running without checking if it is already running or not (as it will do that on its own).

## Configuration

The ZEN APIGateway can be configured/controlled by the configuration and command-line options.

### Application configuration

Application configuration is stored in **appsettings.json** file with some command-line options having the possibility to override the configuration values they are mapped to. The file is usually located at _C:\Program Files\Carl Zeiss\ZenApiGateway\appsettings.json_

Example:

```json
{
  "Logging": {
    "LogLevel": {
      "Default": "Information",
      "Grpc": "Information",
      "Microsoft": "Warning",
      "Microsoft.Hosting.Lifetime": "Information",
      "System": "Warning",
      "ZenApiGateway.Authentication.JWT.TokenGenerator": "Trace"
    }
  },
  "AllowedHosts": "*",
  "Application": {
    "Port": 5002,
    "Address": "localhost"
  },
  "Kestrel": {
    "EndpointDefaults": {
      "Protocols": "Http1AndHttp2"
    }
  }
}
```

The user is expected to modify only the following sections in the configuration file:

- **Logging:LogLevel**
- **Application**
- **Authentication**

### Application options

| Configuration section | Description                                                     |
| --------------------- | --------------------------------------------------------------- |
| Application:Port      | The port to run on                                              |
| Application:Address   | The IP address to run on. Special addresses: 'any', 'localhost' |
| Application:DebugMode | Enable or disable debug mode                                    |

The special addresses have the following meaning/effect:

- **any**: the gateway will listen on the specified port on all network interfaces/IP addresses and both IPv4 and IPv6 protocols
- **localhost**: the gateway will listen on the specified port on localhost and both IPv4 (127.0.0.1) and IPv6 (::1) protocols
- **Specific IPv4 or IPv6 address**: the gateway will listen on the specified port and IP address and protocol

### Authentication options

| Configuration section             | Description                                                                                  |
| --------------------------------- | -------------------------------------------------------------------------------------------- |
| Authentication:Enable             | Enable or disable authentication at all or use insecure connections                          |
| Authentication:CertificatePemPath | Path to the pem certificate to use (with corresponding *.key file next to it)                |
| Authentication:RootCA             | Path to the pem certificate of the root CA to use (with corresponding *.key file next to it) |
| Authentication:ApiKey             | API key used as secret to generate tokens                                                    |

### Command-line options

The ZEN APIGateway can be started with the following command-line options:

| Short name | Long name                       | Description                                                                                  | Overrides configuration parameter |
| ---------- | ------------------------------- | -------------------------------------------------------------------------------------------- | --------------------------------- |
| -p         | --port                          | The port to run on                                                                           | Application:Port                  |
| -a         | --address                       | The IP address to run on. Special addresses: 'any', 'localhost'                              | Application:Address               |
| -c         | --certificate                   | Path to the pem certificate to use (with corresponding *.key file next to it)                | Authentication:CertificatePemPath |
| -r         | --root-ca                       | Path to the pem certificate of the root CA to use (with corresponding *.key file next to it) | Authentication:RootCA             |
|            | --show-console                  | Show console window on start (only available on Windows)                                     |                                   |
| -l         | --log-level                     | Set the default log level                                                                    | Logging:LogLevel:Default          |
| -g         | --generate-global-control-token | Generates a new global control token which replaces the old one                              |                                   |
|            | --help                          | Displays help text                                                                           |                                   |

```powershell
start /wait ZEN APIGateway.exe --show-console
```

**Note:** Currently the "--debug-mode" option doesn't actually change the behavior of the gateway. The only difference is that it show windows notifications (e.g., when an app registers on the gateway) and we have an additional HTTP webpage on URL "/hello" which returns "Hello World!".

### TLS & Certificates

The gateway will use TLS if possible.

- If a certificate is configured, it is used
- Otherwise if a certificate at the default location (C:\ProgramData\Carl Zeiss\ZEN APIGateway\Certificates) is found, it is used
- Otherwise a certificate at the default location is generated and used (using a self-signed root certificate that is also generated)

The gateway uses mTLS to communicate with Zen applications ("api providers"). For that, the same certificate is used as a client certificate (when the gateway connects to Zen the gateway acts as a client). Both applications validate the certificate of the other site. For that, the normal root certificates installed on the machine (either for the user or machine) are used.

If configured, an additional root certificate will be considered that does not need to be installed on the machine. This allows to validate self-signed certificates with the generated root-CA without installing that on the machine.

## Control Management

To prevent unintended or unauthorized use of the system from the outside (i.e. via ZEN API), management of access control is needed.

### Controlling and Monitoring APIs

In order to not limit ZEN API access excessively where not needed, ZEN API methods are put into two categories:

- _monitoring APIs_ are methods that do not have side effects, i.e. do not change the state of the system and thus must not create conflicts when executed at any time. For example, reading a hardware parameter or some other state would be a monitoring method. Access to those is considered uncritical and will not be limited (in addition to authentication).

- _controlling APIs_ are all other methods that may cause conflicts or errors when executed randomly or in an unexpected sequence, for example moving hardware.

### API Mode

_API Mode_ is a way to prevent actions to be started via UI and API at the same time. When _API Mode_ is enabled, the UI is mostly locked and any API calls are allowed. When _API Mode_ is disabled, UI is free but only uncritical _monitoring APIs_ are allowed to be called, i.e. APIs that do not change the system state but only read or monitor it.

It is possible to disable control synchronization and allow (potentially unsafe) usage of ZEN API and UI at the same time for expert users. Such mode is called _Unsupervised API Mode_ and, when enabled, the user is responsible for the alignment of system interactions. Please refer to [Unsupervised API Mode section](#unsupervised-api-mode) for more details.  

Some functions cannot be represented in both modes and need a clear owner. E.g. when exiting _API Mode_ and a controlling ZEN API call (e.g. workflow, experiment or stage movement) is still running, the user will be informed about it and asked to stop it or to stay in _API Mode_.

### Unsupervised API Mode

> **IMPORTANT**: _Unsupervised API Mode_ allows concurrent usage of UI and ZEN API (both _monitoring_ and _controlling_ APIs). This mode is meant for expert users as it is potentially unsafe and the user takes responsibility for the alignment of system interactions.

> :warning: **Use the unsupervised ZEN API mode at your own risk!**

If _Unsupervised API Mode_ is not enabled, only _monitoring API_ calls can be used when in UI.

#### ZEN Core

Enabling and disabling of _Unsupervised API Mode_ can be done in _Maintenance_ -> _General Options_ -> _ZEN API_ using the checkbox "Enable Unsupervised API Mode".

![ZEN core - ZEN API Unsupervised Mode](./images/zenapi_zencore_apimode.png)

If _Unsupervised API Mode_ is enabled, "_API Mode_" button in UI home screen is hidden.

<img src=./images/zenapi_zencore_homescreen.png alt="ZEN core - ZEN API Home Screen button" width=20%>

Information that _Unsupervised API Mode_ is running is shown in the main tool bar of ZEN Core (top right part of the application) if:

- _Unsupervised API Mode_ is enabled, and
- API server is running.

<img src=./images/zenapi_running_core.png alt="ZEN core - API Server is running" width=70%>

#### ZEN

Enabling and disabling of _Unsupervised API Mode_ can be done in _Tools_ -> _Options_ -> _ZEN API_ using the checkbox "Enable Unsupervised API Mode".

![ZEN - ZEN API Unsupervised Mode](./images/zenapi_zenblue_apimode.png)

Information that _Unsupervised API Mode_ is running is shown in the status bar of ZEN (bottom right part of the application) if:

- _Unsupervised API Mode_ is enabled, and
- API server is running.

<img src=./images/zenapi_running_blue.png alt="ZEN (blue) - API Server is running" width=80%>

:warning: _Note: Supervised API Mode is currently not fully supported in ZEN. One can enable Supervised API Mode (i.e., when Unsupervised API Mode is disabled), but there is currently no UI to enable the use of controlling API calls (like API Mode in ZEN Core)._

### API Control Management

In order to coordinate calls to controlling APIs, i.e. those that change the state of the system, the right to do this should be limited to one entity. This entity may consist of multiple processes or applications, but those are responsible then to sync their actions.

To support complex multi-client cases but keep it easier for simple cases, there is currently only one version of API control management:

- **Global API control token**

#### Global API Control Token

The global access control is appropriate for setups with only one client or where multiple clients are orchestrated by other means, e.g. expert knowledge on the processes and their dependencies.

Since the global access control is currently the only enabled version of API control management, it is enabled by default. The token can be changed at any time by either:

- changing the token in the system tray app (Windows only)
- changing the token with a command-line option
- changing the file where it is persisted (`%PROGRAMDATA%\Carl Zeiss\ZEN APIGateway\GlobalControlToken.txt`) and by restarting the gateway so that it loads the new value

A "global control token" is required for calling API methods. The token must be sent in the `control-token` header of the API call and it must match the token in the gateway. If the token is missing, the API call will be aborted with an access control error.

## Activation of ZEN API inside software

In order to be able to use ZEN API and the gateway the toolkit ZEN API needs to activated.

<img src=./images/zenapi_toolkit_active.png alt="ZEN API - Toolkit Activation" width=60%>

## Troubleshooting

This page should give an overview of some common things to try when working with a development version. If this does not help, please contact your local ZEISS microscopy representative.

### Service Unavailable

Ensure that the application providing the called API is:

- running (e.g. ZEN or ZEN Core)
- connected to the gateway
- providing that exact service and method (e.g. that it is actually implemented and included in the currently running profile)

To check basic connection, have a look in the tool-tip of the tray icon of the gateway. It shows which applications are connected and how many services they have registered:

<img src=./images/zenapi_trouble1.png alt="ZEN API - Check running services" width=40%>

### Reset Certificates

Certificates are used to securely communicate between ZEN applications, the gateway, and clients. By default, we use self-signed certificates that are automatically generated by the gateway if not available.

Therefore, if you suspect some issue with them, you can try to delete them and let the ZEn API Gateway generate new ones the next time it is started.

Certificates are located in `C:\ProgramData\Carl Zeiss\ZEN APIGateway\Certificates`

### Common Issues

The following issues can happen due to invalid configuration or usage, but should all be identified by the system and reported with explanatory error messages.

#### Server startup

##### Invalid port

Ports need to be in valid range of 1024 - 65.535. When using ZEN settings dialog, this is ensured automatically.

##### Used port

Ports can only be used by one application, so if another application is already listening of a port that is also configured for either the ZEN API gateway or one of the API providing applications, startup of ZEN API will fail.

##### Blocked port

Some ports may be blocked or reserved by the system and cannot be used by arbitrary applications, even if currently not used actively.

##### Invalid host name / IP address

The host for the gateway may only be:

- "localhost" or "any"
- the corresponding IP representations of "127.0.0.1" or "0.0.0.0"
- another valid IP address of the machine (or rather one of its network adapters)

#### Invoking API methods

##### Missing control token

Clients need to authenticate at the gateway. This can currently only be done with the global control token that can be generated and copied from the context menu of the gateway.

##### Cannot run controlling methods

The error message can look like this: "_Permission denied - Execution of API methods that can change the system state is currently not allowed_".

Methods marked as controlling require that ZEN is in _API Mode_ (currently ZEN Core only) or configured to run _unsupervised API Mode_ (ZEN Core and blue edition). If this is not the case, API clients should get a proper error message explaining the issue.

In such cases, please also check if the proper control token is sent to the gateway with gRPC request.

##### SSL issue on client side

API clients need to use TLS encryption when connecting to the gateway. They may, however, choose to validate the server certificate or not (although it is highly recommended when the client is not on the same machine as the gateway).

## Glossary

| Term                       | Definition                                                                                                                                                                                                                                                                                                                                                                                                          |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **ZEN API**                | The whole product – or some part of it – depending on the context.                                                                                                                                                                                                                                                                                                                                                  |
| **ZEN API Infrastructure** | The **internal** framework that allows to add and implement new APIs.                                                                                                                                                                                                                                                                                                                                               |
| **API Provider**           | An application in the ZEN ecosystem that offers APIs (e.g., ZEN Blue Client, ZEN Core Client, ZEN Service, MTB, etc.).                                                                                                                                                                                                                                                                                              |
| **ZEN API Gateway**        | A small application that:<br><br>- needs to be installed with each system that should run ZEN API<br>- serves as single point of contact for API clients (i.e. one address to connect to)<br>- handles authentication and some other common concerns<br>- forwards API calls to the proper API provider (of potentially multiple ones that can be registered)<br>- can be considered part of ZEN API infrastructure |
| **API Server**             | Server supplied by the API infrastructure that must be started inside each API Provider.                                                                                                                                                                                                                                                                                                                            |
| **API Client**             | Any application (written in any language) that interacts with an API Provider via ZEN API.                                                                                                                                                                                                                                                                                                                          |
| **gRPC**                   | The transport technology/protocol used by ZEN API.<br><br>Google-developed, high-performance RPC framework that uses HTTP/2 and Protocol Buffers for fast, strongly-typed, cross-language communication.                                                                                                                                                                                                            |
| **Proto File**             | Protobuf-language description of a portion of the API (as used by gRPC).                                                                                                                                                                                                                                                                                                                                            |

## Python Examples

These examples are meant to "play around" and test ZEN API functionality. They come without any warranty and can be used at your own risk. See also [DISCLAIMER](#disclaimer)

> **REMARK**: In order to run the examples using the AI-based online segmentation the example environment contains also packages like PyTorch & CUDA etc., which are not required to run ZEN API of course. But without them the AI models can not be executed.

### Python Environment

The supported API packages and utilities require Python 3.12-3.15
(`>=3.12,<3.16`). Optional GUI, CZI and model dependencies can have narrower
requirements. The supplied [env_zenapi.yml](python_examples/python_env/env_zenapi.yml)
and [env_smartmic.yml](python_examples/python_env/env_smartmic.yml) both use Python 3.12.

The `smartmic` environment is much larger and includes GPU/model dependencies
for the AI examples. Neither environment file installs the repository's API
or utility package; install those separately as described below.

#### Prerequisites

- Make sure the ZEN API gateway is installed
- Generate the control token
- Install conda or [miniconda](https://docs.anaconda.com/free/miniconda/) or [miniforge](https://conda-forge.org/miniforge/) base environment
- Optional: Activate shell integration via `conda init` or `conda init powershell` etc.

From the `ZEN-API` directory, create and activate the example environment:

```powershell
conda env create --file .\python_examples\python_env\env_zenapi.yml
conda activate zenapi
```

> **IMPORTANT**: Please feel free to use your own environment and install only the packages you really need!

#### Install the Python packages

Choose the generated API matching your ZEN installation using the
[version table](#documentation). With the intended environment active, install
that API and the utility package from the `ZEN-API` directory. For API
`2026.11.1`:

```powershell
python -m pip install .\python_packages\zen_api-2026.11.1 .\zen_api_utils
```

For downloaded distributions, install the matching API and utility wheels.
GitHub Releases and workflow artifacts are not Python package indexes; see the
[utility installation guide](zen_api_utils/README.md#installation) for local
wheel installation and optional extras.

The separate `zen_api_utils_experimental` package is needed only for unsupported
direct CZEXP XML editing. It is not installed by the command above or the `all`
extra. To opt in explicitly, run from the same directory:

```powershell
python -m pip install ".\zen_api_utils[experimental]" .\zen_api_utils_experimental
```

#### Python Scripts

Examples are organized by task under [python_examples](python_examples/README.md).
The main folders are:

```txt
ZEN-API/
|-- images/
|-- packaging/
|-- protofiles/
|-- python_examples/
|   |-- acquisition/
|   |-- ai_models/
|   |-- cd7/
|   |   |-- common/
|   |   |-- workflow/
|   |   `-- workflow_improved/
|   |-- config/
|   |   `-- data/
|   |-- experiment_files/
|   |-- experimental/
|   |-- focus/
|   |-- hardware/
|   |-- image_analysis/
|   |-- python_env/
|   |-- shared/
|   |-- streaming/
|   |-- tests/
|   `-- zencore_jobs/
|-- python_packages/
|-- zen_api_utils/
|-- zen_api_utils_experimental/
`-- README.md
```

The former `python_examples/cd7_workflow/` directory is now
[cd7/workflow/](python_examples/cd7/workflow/README.md). Shared analysis helpers
live in [cd7/common/](python_examples/cd7/common/README.md), with compatibility
exports at the new original-workflow helper paths. The guarded variant is in
[cd7/workflow_improved/](python_examples/cd7/workflow_improved/README.md).
Update saved IDE launch configurations and external imports to the new paths.

Run scripts directly from an IDE or start Python in `ZEN-API` when importing
`python_examples...`. Shared resource defaults resolve relative to the repository,
not the working directory. See the [running instructions](python_examples/README.md#running-and-configuring-examples).

### Configuration File

Adapt the shared [connection template](python_examples/config/config.ini) to the
gateway address, certificate and token for your installation. Examples requiring
private settings expect `python_examples/config/my_config.ini`; copy the template
there and keep credentials out of Git. The default template is:

```ini
[api]
host = 127.0.0.1
port = 5002
cert_file = C:\ProgramData\Carl Zeiss\ZenApiGateway\Certificates\ZenApiPersonalSigningRootCA.pem
control-token = your_token_here
```

Bundled fixtures are under [config/data/](python_examples/config/data/). Set
`ZEN_API_EXAMPLES_DATA_DIR` before importing examples to select another dataset;
relative overrides resolve against `python_examples`, not the working directory.
See the [data configuration guide](python_examples/config/README.md).

Guarded CD7 motion additionally requires an instrument-calibrated copy of
[cd7_profile.template.json](python_examples/config/cd7_profile.template.json).
The supplied null-filled template cannot initiate guarded motion. Follow the
[improved workflow calibration instructions](python_examples/cd7/workflow_improved/README.md)
before running it on hardware; offline tests do not establish hardware qualification.

### Python - Outlook

ZEN API is still very new and under constant development. Expect frequent changes.

## DISCLAIMER

The provided examples are free to use for everybody. Carl Zeiss Microscopy GmbH's ZEN software undertakes no warranty concerning the use of those scripts, image analysis settings and ZEN experiments.

> :warning: **Use ZEN API and the examples at your own risk!**

Additionally Carl Zeiss Microscopy GmbH's ZEN software allows connection and usage to the third party software packages.
Therefore Carl Zeiss Microscopy GmbH undertakes no warranty concerning those software packages, makes no representation that they will work on your system and/or hardware and will not be liable for any damages caused by the use of any scripts or examples inside this repository.

By using any of those examples you agree to this disclaimer.

Version: 2026.12.11

Copyright (c) 2026 Carl Zeiss AG, Germany. All Rights Reserved.
