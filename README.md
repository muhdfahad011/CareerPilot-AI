# CareerPilot AI



An autonomous career operations platform designed to manage the job search and application lifecycle, from discovering relevant opportunities to tracking applications and recruiter communications.



## Core Goals



- Discover relevant jobs worldwide, excluding Israel.

- Support autonomous job discovery as well as user-provided job URLs.

- Evaluate job descriptions against the user's verified profile.

- Tailor CV copies and generate cover letters without inventing qualifications or experience.

- Follow each employer's stated application instructions.

- Support application workflows through official application channels.

- Track applications, submitted documents, correspondence, and outcomes.

- Monitor supported communication channels for recruiter responses and interview invitations.

- Provide a dashboard with complete activity visibility and user controls.



## Principles



- Never fabricate user information or application answers.

- Preserve the original master CV.

- Keep an audit trail of actions and submitted documents.

- Respect website terms, access controls, and anti-automation protections.

- Request user approval for uncertain, sensitive, or legally binding actions.

- Keep private data and credentials out of source control.

- Prefer free and open-source technologies wherever practical.



## Current Implementation



The project currently has a Python backend with the following capabilities:



### Backend Foundation

- FastAPI application structure and API endpoints.

- SQLAlchemy database models and session management.

- Alembic database migration infrastructure.

- SQLite database support.

- Automated backend tests.



### Company Discovery

- Company discovery using Wikidata and GLEIF sources.

- Company registry and persistence.

- Company career-page discovery and crawling.

- Job-board identification and verification.

- Company job-board registration and management.



### Job Discovery

- Greenhouse and Lever job-board integrations.

- Provider-specific job retrieval and normalization.

- Job metadata extraction, including location and country.

- Duplicate detection and database persistence.

- Global discovery orchestration across active companies with verified supported job boards.

- Per-board and per-job failure handling and discovery reporting.



### Candidate and Application Data

- Candidate profile CRUD endpoints.

- Database models for applications and communications.

- Job and company management APIs.



## Current Limitations



The following capabilities are part of the product roadmap and are not yet fully implemented:



- CV upload, parsing, and verified-fact provenance.

- Immutable master CV storage and role-specific CV generation.

- Automated cover-letter generation.

- Job-fit scoring and eligibility evaluation.

- Enforcement of worldwide job-search policies, including Israel exclusion.

- Automated application submission and browser workflows.

- Recruiter discovery and conditional outreach.

- Recruiter email monitoring and response tracking.

- Frontend dashboard and user interface.

- Background scheduling and remote execution.

- Authentication, production deployment, and operational security.



The existing application and communication models provide data foundations; they do not yet implement complete application or communication workflows.



## Technology



- **Language:** Python

- **API Framework:** FastAPI

- **ORM:** SQLAlchemy

- **Database:** SQLite

- **Migrations:** Alembic

- **Validation:** Pydantic

- **Testing:** Pytest

- **Job Sources:** Greenhouse and Lever

- **Company Discovery:** Wikidata and GLEIF



Additional technologies will be selected as development progresses, prioritizing free and open-source solutions.



## Development Status



Development is ongoing. The current focus is stabilizing and reviewing the backend discovery foundation, validating database behavior, strengthening automated tests, and maintaining reliable repository history before moving into the next development phase.



## Project Direction



CareerPilot AI is intended to become a transparent, safety-conscious career operations agent that can discover opportunities, evaluate eligibility, prepare application materials, assist with submissions, and track the complete job-search lifecycle.



All candidate information and application responses must remain truthful, traceable, and subject to appropriate user controls.
