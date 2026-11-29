# AccessCheck AI – Website Accessibility Auditor

AccessCheck is an AI-powered website accessibility auditing tool designed to make the internet more inclusive for people with disabilities.

The application analyses a webpage's HTML to identify common accessibility barriers and uses Groq to explain detected issues, describe their real-world impact and recommend actionable code improvements.

## Project Objective

Many websites contain accessibility barriers that make it difficult for people with disabilities to access information, navigate webpages or interact with online services.

AccessCheck aims to bridge this gap by combining automated accessibility checks with AI-generated explanations, making digital accessibility easier to understand and implement for developers and website owners.

## Accessibility Categories

AccessCheck targets accessibility barriers affecting users with:

- **Visual impairments:** Including blindness and low vision.
- **Hearing impairments:** Including deafness and partial hearing loss.
- **Motor impairments:** Including difficulties using a mouse or interacting with standard input devices.
- **Cognitive and learning disabilities:** Including difficulties understanding and navigating poorly structured content.

## Key Features

- Website URL-based accessibility analysis.
- Automated rule-based HTML inspection.
- 16 accessibility checks.
- AI-powered explanations of detected issues.
- Real-world examples of how accessibility barriers affect users.
- AI-generated HTML code corrections.
- Structured accessibility reports.
- Identification of issues requiring human verification.
- Copyable code recommendations.

## Supported Accessibility Checks

| Category | Check IDs | Accessibility checks |
|---|---|---|
| Image accessibility | AC-01, AC-15 | Missing alternative text, unnamed image buttons |
| Interactive elements | AC-02, AC-04 | Unnamed buttons and links |
| Form accessibility | AC-03, AC-16 | Missing form labels, unnamed fieldsets and related radio groups |
| Document structure | AC-05, AC-06, AC-07 | Skipped heading levels, missing/empty page title, missing/empty document language |
| Multimedia accessibility | AC-08 | Missing detectable native video caption tracks |
| Embedded content | AC-09 | Missing iframe accessible names |
| Table accessibility | AC-10 | Missing data-table headers and ambiguous headerless tables |
| ARIA accessibility | AC-12, AC-13 | Invalid roles/properties/values and broken ID references |
| HTML structure | AC-11 | Duplicate nonempty HTML IDs |
| Keyboard navigation structure | AC-14 | Positive `tabindex` values |

These categories describe implemented checks, not complete coverage of every disability or accessibility requirement.

## How It Works

1. The user enters a publicly accessible webpage URL.
2. AccessCheck retrieves the webpage's HTML content.
3. The rule-based accessibility engine inspects the HTML for accessibility issues.
4. Detected issues and their relevant HTML context are passed to Groq.
5. Groq generates explanations, real-world impact descriptions and recommended code improvements.
6. The application presents the findings in a structured accessibility report.

## Role of Artificial Intelligence

AccessCheck uses Groq to help users understand and resolve accessibility issues identified by the rule-based detection engine.

For each detected issue, the AI can provide:

- A simple explanation of the accessibility problem.
- Information about affected users.
- A realistic example of the difficulties users may experience.
- A recommended solution.
- Corrected HTML code, where applicable.
- An explanation of why the recommended correction works.

AI is used as an accessibility assistance and remediation tool rather than as the primary detection engine.

AccessCheck does not generate subjective accessibility ratings, severity scores or compliance percentages.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application logic |
| Streamlit | User interface and accessibility reports |
| Requests | Website HTML retrieval |
| BeautifulSoup | HTML parsing and element extraction |
| Groq API | Accessibility explanations and code recommendations |
| HTML and ARIA | Accessibility analysis |
| Git | Version control |

## Getting Started

### Prerequisites

Before running the application, ensure that you have:

- Python 3.11 or later.
- Git.
- pip package manager.
- An active internet connection.
- Your own Groq API key for AI explanations (optional for rule-based analysis).

### 1. Clone the Repository

```bash
git clone <repository-url>
cd accessibility-checker
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate the virtual environment.

**macOS/Linux:**

```bash
source .venv/bin/activate
```

**Windows:**

```bash
.venv\Scripts\activate
```

### 3. Install Dependencies

```bash
python -m pip install -e .
```

### 4. Obtain a Groq API Key

Obtain a key from the [Groq Console](https://console.groq.com/keys). AccessCheck uses Groq, not the Grok/xAI API. Account access, model availability and usage limits depend on your provider account.

### 5. Configure AI in the Sidebar

After starting the application:

1. Enter your key in the masked **Groq API key** field.
2. Select a **Groq model**.
3. Submit a webpage or retry unavailable explanations from an existing report.

Keys are held in the current Streamlit session and are not written to disk by the app. AccessCheck does not load keys or models from `.env`, environment variables or `.streamlit/secrets.toml`. Clearing the key field disables AI for upcoming requests; deterministic analysis remains available.

The model dropdown currently offers:

| Display name | Model ID |
|---|---|
| GPT-OSS 20B (default) | `openai/gpt-oss-20b` |
| GPT-OSS 120B | `openai/gpt-oss-120b` |
| Qwen 3.8 27B | `qwen/qwen3.8-27b` |
| Muse Spark Open | `meta-models/muse-spark-open` |

Changing the model or key affects subsequent requests and manual retries; completed explanations are retained.

### 6. Run the Application

```bash
streamlit run app.py
```

Open the application in your browser:

```
http://localhost:8501
```

## Using AccessCheck

1. Launch the application.
2. Enter your Groq key and choose a model in the sidebar if you want AI explanations.
3. Enter the URL of a publicly accessible webpage.
4. Click **Analyse Website**.
5. Review the rule report while AI explanations are generated.
6. Filter the detected issues using **Accessibility check** in the sidebar.
7. Expand findings to explore AI explanations and recommended solutions.
8. Copy suggested code and review it before implementation.

## Understanding the Report

The report shows submitted and analysed URLs, three KPI cards, a styled overview of all 16 checks, and expandable findings. The analysed URL can differ after redirects.

| Status | Meaning |
|---|---|
| PASS | Applicable elements were evaluated and the implemented rule found no issue. |
| FAIL | At least one definite failure of the implemented rule was detected. |
| REQUIRES VERIFICATION | A specifically defined ambiguity needs human review. |
| NOT APPLICABLE | No applicable elements remained for that check. |
| ERROR | The checker could not complete that rule; analysis is incomplete. |


### When Human Verification Is Required

Verification findings are restricted to:

- **AC-05:** an ascending jump over a heading level. A missing H1 or multiple H1s alone is not flagged.
- **AC-08:** a native video without a caption track with a nonempty source; HTML cannot establish whether captions are needed or embedded in the media.
- **AC-10:** a headerless native table whose data/layout purpose remains ambiguous. Explicit data-table roles without headers fail. Conservative layout heuristics exclude single-cell wrappers and combined structural/presentation evidence; width or border settings alone are insufficient.
- **AC-16:** unnamed fieldsets containing controls or same-name radio groups lacking a shared group name where a description may be necessary.

AI explains these existing flags but cannot change statuses or introduce additional verification findings. Uncertain repairs can produce conditional advice or withheld corrected HTML without changing a definite failure into a verification finding. Empty image `alt` attributes are accepted; missing `alt` attributes fail AC-01.

## Website Retrieval and Data Handling

Only public HTTP/HTTPS webpages are accepted. The app rejects credentials embedded in URLs, private/special network addresses, authentication responses, password forms, and non-HTML content. Password-form detection is conservative and may also reject public registration pages.

Retrieval validates every redirect and DNS destination, pins connections to a validated public address, and preserves TLS certificate/hostname checks. Limits are five redirects, 5 MiB of decoded HTML, five-second connection/read timeouts, and a 30-second retrieval worker deadline. No linked pages or embedded media are fetched.

## Project Structure

```text
app.py                     Streamlit entry point and session workflow
accesscheck/
  analysis.py              Sixteen deterministic rules
  html.py, aria.py          Parsing, naming and ARIA validation
  tables.py                Table-header checks and layout exclusions
  retrieval.py             Safe public webpage retrieval
  models.py                Finding and analysis models
  ai.py                    Groq requests, validation and processing states
  report.py, ui.py          Report interactions, styling and sidebar settings
  formatting.py            Plain-text output
  data/aria-1.2.json        Bundled WAI-ARIA 1.2 catalog
scripts/build_aria_catalog.py  Catalog generation from a local W3C snapshot
tests/                     Rule, network, AI and Streamlit tests
  fixtures/                Passing and intentionally problematic HTML examples
pyproject.toml             Dependencies and package configuration
AccessCheck_MVP_Scope.md    Product scope
```

## Sample Websites for Testing

The following websites provide useful accessibility testing examples.

| Website | URL |
|---|---|
| W3C Inaccessible Demonstration | https://www.w3.org/WAI/demos/bad/before/home.html |
| W3C Improved Demonstration | https://www.w3.org/WAI/demos/bad/after/home.html |
| W3C Inaccessible Survey | https://www.w3.org/WAI/demos/bad/before/survey.html |
| W3C Improved Survey | https://www.w3.org/WAI/demos/bad/after/survey.html |
| W3C Web Accessibility Initiative | https://www.w3.org/WAI/ |


## References

- [Web Content Accessibility Guidelines (WCAG)](https://www.w3.org/WAI/standards-guidelines/wcag/)
- [W3C Web Accessibility Initiative](https://www.w3.org/WAI/)
- [W3C Before and After Demonstration](https://www.w3.org/WAI/demos/bad/)
- [Groq API Documentation](https://console.groq.com/docs/)
- [Streamlit Documentation](https://docs.streamlit.io/)

---

**AccessCheck — Making digital accessibility easier to understand and implement.**
