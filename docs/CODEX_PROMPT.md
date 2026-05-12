# CODEX_PROMPT

You are an expert Python developer and web automation engineer.

Build a Python 3.11+ CLI project called "eduDownload".

The goal is to create a command line tool for a user's own eduvidual.at account. The tool should log in, show all visible courses/subjects, let the user select a course, analyze the course structure, resolve downloadable resources, and download all course materials into a clean local folder structure.

Important legal and safety rules:
- This tool is only for the user's own Eduvidual account.
- Do not bypass authentication.
- Do not bypass permissions.
- Do not guess hidden course IDs.
- Do not solve captchas.
- Do not scrape content the logged-in user cannot access.
- Do not store passwords in plain text.
- Do not log cookies, session IDs, sesskey values, passwords or tokens.
- Do not include private saved Eduvidual HTML files in the repo.
- Add a disclaimer to README: users must respect school rules, copyright and platform terms.

Context about eduvidual.at:
Eduvidual is Moodle-based.
The login page is:
https://www.eduvidual.at/login/index.php

The login form is a normal Moodle form:
<form class="login-form" action="https://www.eduvidual.at/login/index.php" method="post" id="login">

It contains:
- username
- password
- hidden logintoken
- hidden anchor

There is also a Bildungsportal / Shibboleth identity provider link, but Version 1 should focus on the normal Moodle login using httpx. Prepare the architecture so a Playwright login fallback can be added later if SSO is required.

After login, the dashboard is:
https://www.eduvidual.at/my/

The dashboard contains course cards like:
<div class="card course-card" data-region="course-content" data-course-id="...">

and course links like:
<a href="https://www.eduvidual.at/course/view.php?id=...">

Course pages contain a Moodle course index and activities. Important links include:
- /course/section.php?id=...
- /mod/resource/view.php?id=...
- /mod/page/view.php?id=...
- /mod/folder/view.php?id=...
- /mod/assign/view.php?id=...
- /pluginfile.php/...

Very important:
Do not download /mod/resource/view.php?id=... as the final file.
Open the resource page first, then resolve the real file URL.
The real file URL is usually a /pluginfile.php/... URL.

Build the project with this structure:

eduDownload/
├── eduDownload/
│   ├── __init__.py
│   ├── __main__.py
│   ├── Session.py
│   ├── Course.py
│   ├── Resource.py
│   ├── Downloader.py
│   ├── cli_tool.py
│   ├── exceptions.py
│   └── utils.py
├── docs/
├── README.md
├── requirements.txt
└── setup.py

Use:
- Python 3.11+
- httpx.AsyncClient
- BeautifulSoup
- lxml
- rich or tqdm
- pathlib
- getpass
- logging
- dataclasses
- typing
- asyncio

Detailed workflow:
1. Start the CLI.
2. Ask for username or email.
3. Ask for password using getpass.
4. Create an httpx.AsyncClient with cookies enabled, redirects enabled, and a realistic User-Agent.
5. GET https://www.eduvidual.at/login/index.php
6. Parse the login form and extract logintoken.
7. POST username, password, logintoken and anchor to /login/index.php.
8. Follow redirects.
9. Verify login success.
10. Fetch https://www.eduvidual.at/my/
11. Parse course cards.
12. Print all found courses as a numbered CLI list.
13. Let the user choose one course.
14. Open the selected course URL.
15. Extract section links.
16. Extract activity links.
17. Resolve each Resource.
18. Download all resolved file URLs.
19. Save files under Eduvidual_Downloads/<CourseName>/<SectionName>/<Filename>.
20. Sanitize all paths.
21. Avoid overwriting duplicates.
22. Log success and failure.
23. Print a final summary.

Parsing hints:
For dashboard courses:
- Search div.card.course-card[data-course-id]
- Inside each card search a[href*="/course/view.php?id="]
- Use a.coursename text for title if available
- Otherwise use span.sr-only text

For course sections:
- Search a[href*="/course/section.php?id="]
- Search .courseindex-section
- Read text from a[data-for="section_title"] or .courseindex-link

For activities:
- Search a.courseindex-link[href*="/mod/"]
- Search li.courseindex-item[data-for="cm"]
- Search li.activity or .activity-wrapper
- Search class names containing modtype_resource, modtype_page, modtype_folder, modtype_assign
- Collect activity title from link text

For downloadable URLs:
- URLs containing /pluginfile.php/
- URLs ending with common file extensions:
  .pdf, .doc, .docx, .ppt, .pptx, .xls, .xlsx, .zip, .png, .jpg, .jpeg, .txt, .csv, .vhd, .vhdl, .c, .cpp, .h, .py, .html

Now implement the complete project with all files.
Make the code production-quality, modular, readable, robust and easy to adjust after testing on the real Eduvidual website.
