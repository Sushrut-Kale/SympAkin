# Optional deployment workspaces

| Edition | Runnable surface | Dependencies and status |
| --- | --- | --- |
| Full Local | Start the local research checkout with the Windows launcher. | Optional graph, speech and NLP inputs stay on the workstation. See the [local guide](../documentation/current/GETTING_STARTED.md). |
| Web Hybrid | The compiled React frontend expects same-origin API paths. | An authenticated private gateway would need to serve both the static application and the local backend to authorized researchers. No gateway or external endpoint has been provisioned. Cross-origin browser access to a researcher's loopback is not an integration contract. |
| Web Lite | The curated core supplies text reasoning, staged evidence and interactive 3D. | Use the extracted local package for the tested low-resource edition. A hosted backend requires new security, capacity and deployment verification. |
| Portfolio | Static screenshots, synthetic walkthrough, architecture and benchmark table. | Prepare the static directory locally with the command below. It has no assessment backend integration. |

From the repository root, run `python deployment/prepare_portfolio.py`. Open `deployment/portfolio/public/index.html` locally. The included static-host configuration has no selected Firebase project, credentials, analytics, database or API proxy. Hosting plans and quotas were not used to infer compatibility. No hosting resources are needed to view the local output.

The core application, medical histories, session DBs, API secrets, research weights and private recovery archive do not belong in the static hosting directory.
