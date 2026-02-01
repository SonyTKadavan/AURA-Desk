
📄 PRODUCT REQUIREMENTS DOCUMENT (PRD v2)
Project: AURA Desk
AI-Assisted Unified Resolution & Assignment Desk
Purpose of this PRD:
This document is the single source of truth for building AURA Desk using an agent-based code editor.
It defines WHAT the system must do.
It intentionally avoids implementation details unless required for correctness.
________________________________________
1. Problem Statement (Locked)
Traditional helpdesk systems face:
•	Manual ticket triage
•	Slow and inconsistent assignment
•	Incorrect routing due to human error
•	High workload on L1 teams
•	No structured self-service for repeated issues
As ticket volume grows, manual routing does not scale and increases SLA risk.
________________________________________
2. Solution Summary (High-level)
AURA Desk is an AI-assisted internal helpdesk system that:
•	Uses ML to understand tickets
•	Uses rules to assign ownership
•	Uses semantic search to enable self-service
•	Keeps humans in control at all times
Design principle:
ML assists understanding.
Rules enforce responsibility.
Humans retain authority.
________________________________________
3. Explicit Non-Goals (Very Important)
AURA Desk will NOT:
•	Auto-resolve tickets without user confirmation
•	Use ML or LLMs to assign engineers
•	Learn from production data automatically
•	Replace engineers or tech leads
•	Perform autonomous decision-making
These are intentionally excluded.
________________________________________
4. User Roles
Role	Responsibility
End User	Submits tickets, views status
Engineer	Works on assigned tickets
Tech Lead	Oversees department tickets, escalations
Admin	Governs system, AI behavior, users
________________________________________
5. System Flow (Authoritative)
Ticket Submitted
   ↓
Self-Service Attempt (KB + Semantic Search)
   ↓ (if unresolved)
ML Classification (Category + Priority + Confidence)
   ↓
Confidence Gate
   ↓
Rule-Based Assignment
   ↓
Engineer Resolution
   ↓
Admin-Governed Knowledge Base Update
________________________________________
6. Core Functional Modules
________________________________________
MODULE 1: Ticket Intake
FR-1.1 Ticket Creation
•	User submits:
o	Title (required)
o	Description (required)
o	Optional attachment
•	System generates ticket ID
•	Status → OPEN
________________________________________
MODULE 2: Self-Service Resolution (RAG)
FR-2.1 Knowledge Base
•	KB contains only resolved tickets
•	Each KB entry includes:
o	Problem text
o	Resolution
o	Metadata (category, tags)
FR-2.2 Semantic Search
•	Ticket text is embedded
•	Similar KB entries are retrieved
•	LLM is used only to:
o	Summarize retrieved resolutions
o	Rephrase in user-friendly language
•	LLM must not answer without retrieval
FR-2.3 User Decision
•	User can:
o	Close ticket (resolved)
o	Proceed to ML classification
________________________________________
MODULE 3: ML Classification Engine
FR-3.1 Purpose
ML is used only to understand the ticket, not to assign engineers.
FR-3.2 Inputs
•	Ticket title
•	Ticket description
FR-3.3 Outputs
•	Category (Queue)
•	Priority (Low / Medium / Critical)
•	Confidence score
FR-3.4 Confidence Definition
•	Confidence = max predicted probability
•	Final confidence = min(category_confidence, priority_confidence)
________________________________________
MODULE 4: Confidence Gate
FR-4.1 Threshold Rule
•	If confidence ≥ admin-defined threshold → auto-assignment allowed
•	If confidence < threshold → admin review required
Confidence does not pick engineers.
________________________________________
MODULE 5: Rule-Based Assignment Engine
FR-5.1 Department Mapping
•	Category → Department mapping is admin-defined
•	Mapping is deterministic
FR-5.2 Engineer Eligibility
An engineer is eligible if:
•	Belongs to the mapped department
•	Is active
FR-5.3 Skill Matching
•	Engineers have admin-defined skill tags
•	Ticket keywords are matched against skill tags
•	Matching is deterministic (set overlap / scoring)
FR-5.4 Load Balancing
•	Among eligible engineers:
o	Choose lowest active ticket count (default)
o	Or round-robin (configurable)
FR-5.5 Fallback
•	If no engineer matches:
o	Ticket routed to Admin for manual assignment
________________________________________
MODULE 6: Engineer Workspace
Engineers can:
•	View assigned tickets
•	Update status
•	Add internal notes
•	Request additional details
•	Resolve tickets
________________________________________
MODULE 7: Tech Lead Oversight
Tech Leads can:
•	View department tickets
•	Assist engineers
•	Suggest reassignment
•	Handle escalations
________________________________________
MODULE 8: Admin Governance
Admins control:
•	Confidence thresholds
•	Category → Department mapping
•	Engineer skills
•	Assignment rules
•	Knowledge Base approvals
•	Audit logs
________________________________________
7. Data Separation (Critical)
Data Asset	Purpose
ML Dataset	Ticket classification only
Knowledge Base	Self-service & RAG
Engineer Data	Assignment rules
Logs	Audit & explainability
These must never be mixed.
________________________________________
8. Non-Functional Requirements
Requirement	Description
Explainability	All decisions logged
Determinism	Same input → same output
Auditability	Assignment reasons stored
Scalability	Supports thousands of tickets
Security	RBAC, hashed passwords
________________________________________
9. Success Metrics
•	Reduction in manual triage
•	High-confidence auto-assignment rate
•	Low admin override rate
•	Faster average assignment time
________________________________________
10. Future Enhancements (Explicitly Out of Scope Now)
•	ML-assisted assignment suggestions
•	Advanced embeddings for classification
•	SLA prediction
•	Chat-based support
________________________________________
11. One-Line System Definition (Use Everywhere)
AURA Desk uses machine learning to understand tickets and deterministic rules to enforce ownership, ensuring scalable, explainable, and human-governed helpdesk automation.
________________________________________
✅ PRD STATUS (for Code Editor)
Criterion	Status
Ambiguity-free	✅
Agent-safe	✅
Industry-aligned	✅
MCA-appropriate	✅
Extensible	✅
