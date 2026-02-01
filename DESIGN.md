
# 🎨 UI / UX DESIGN DOCUMENT

## Project: **AURA Desk**

**AI-Assisted Unified Resolution & Assignment Desk**

---

## 1. UI/UX Design Principles (Locked)

These principles guide **all UI decisions**:

1. **Clarity over cleverness**
   No hidden automation. AI actions are visible and explainable.

2. **Role-based simplicity**
   Each role sees **only what they need**.

3. **Decision transparency**
   When AI or rules act, the UI explains *why*.

4. **Minimal cognitive load**
   No clutter, no dashboards with fake metrics.

5. **Enterprise-neutral look**
   Clean, professional, non-flashy.

---

## 2. User Roles & UI Scope

| Role      | UI Access                             |
| --------- | ------------------------------------- |
| End User  | Ticket creation, self-service, status |
| Engineer  | Assigned tickets, resolution          |
| Tech Lead | Department overview, escalation       |
| Admin     | Governance, configuration, analytics  |

Each role has a **separate dashboard experience**.

---

## 3. Global UI Structure

```
Top Navigation Bar
 ├── Logo (AURA Desk)
 ├── Role-based menu
 ├── Notifications
 └── Profile / Logout

Main Content Area
 ├── Page-specific content
 └── Contextual actions

Status Indicators
 ├── Ticket status
 ├── Priority
 └── Confidence (when applicable)
```

---

## 4. Authentication Screens (All Roles)

---

### 4.1 Login Screen

**Purpose:** Secure access

**UI Elements:**

* Email input
* Password input
* Login button
* Error message area

**Behavior:**

* On success → redirect based on role
* On failure → inline error (no popups)

---

### 4.2 User Registration Screen (End User only)

**Fields:**

* Name
* Email
* Password
* Confirm password

**UX Rules:**

* Simple validation
* No role selection
* Role = USER by default

---

### 4.3 First-Time Login (Engineer/Admin)

**Trigger:** Temporary password login

**UX:**

* Force password reset screen
* Cannot skip
* Success → dashboard

---

## 5. End User UI Design

![Image](https://www.geckoboard.com/uploads/helpdesk_dashboard_example_geckoboard.png)

![Image](https://www.helpspot.com/images/features/ticket-ui.png)

![Image](https://cdn.dribbble.com/userupload/13096055/file/original-abbf7c81d9229fba7241288cddb27508.jpg)

---

### 5.1 User Dashboard

**Primary goal:** Submit and track tickets

**Components:**

* “Create New Ticket” button
* Ticket list table:

  * Ticket ID
  * Status
  * Priority
  * Assigned Engineer
  * Last updated

No analytics, no charts.

---

### 5.2 Create Ticket Screen

**Fields:**

* Title (single line)
* Description (multi-line)
* Attachment upload (optional)

**Primary CTA:**
`Submit Ticket`

After submission:

* Show ticket ID
* Show next step options

---

### 5.3 Self-Service Resolution Screen

**Trigger:** After ticket submission OR button click

**UI Sections:**

1. **Ticket Summary**
2. **Suggested Solutions (KB-based)**
3. **Decision Buttons**

   * “This solved my issue”
   * “Still need help”

**UX Rules:**

* Solutions are collapsible
* Each solution shows:

  * Short summary
  * Source reference (KB ID)

No chatbot UI.

---

### 5.4 Ticket Status View

**Visible Info:**

* Current status
* Assigned engineer (if any)
* Priority
* Timeline of updates

**Optional:**
Respond to “request more details”

---

## 6. Engineer UI Design

![Image](https://cdn.dribbble.com/userupload/13096055/file/original-abbf7c81d9229fba7241288cddb27508.jpg)

![Image](https://www.slideteam.net/media/catalog/product/cache/1280x720/e/n/engineering_technical_support_process_workflow_slide01.jpg)

![Image](https://cdn.dribbble.com/userupload/14444774/file/original-6de4e32b77d2bb40151d61ea6dbb6f1c.png?format=webp\&resize=400x300\&vertical=center)

---

### 6.1 Engineer Dashboard

**Primary goal:** Work tickets efficiently

**Layout:**

* Left: Ticket list
* Right: Selected ticket details

**Ticket List Columns:**

* Ticket ID
* Priority (color-coded)
* Status
* SLA indicator (optional)

---

### 6.2 Ticket Detail Panel

**Sections:**

1. Ticket description
2. Attachments
3. Internal notes (engineer-only)
4. AI Assistance (read-only)
5. Action buttons

---

### 6.3 AI Assistance Panel (Read-only)

**Shows:**

* Similar resolved tickets
* KB articles
* AI-generated summary

**Important UX rule:**

* Clearly label:
  *“AI-suggested reference (not auto-action)”*

---

### 6.4 Resolution Flow

**Actions:**

* Update status
* Request more info
* Resolve ticket

**On Resolve:**

* Mandatory resolution summary
* Confirm action

---

## 7. Tech Lead UI Design

---

### 7.1 Department Overview Dashboard

**Shows:**

* All department tickets
* Filters by:

  * Engineer
  * Priority
  * Status

No editing by default.

---

### 7.2 Escalation View

**Capabilities:**

* View stuck tickets
* Suggest reassignment
* Add comments

Tech Leads **do not override AI rules directly**.

---

## 8. Admin UI Design (Governance-Centric)

![Image](https://s.tmimgcdn.com/scr/800x500/92200/helpdesk-management-admin-dashboard-ui_92238-1-original.jpg)

![Image](https://cdn.dribbble.com/userupload/43770653/file/original-93bba0000492c86dd3e7219d906e4277.png?crop=0x0-1315x986\&format=webp\&resize=400x300\&vertical=center)

![Image](https://www.servicenow.com/blogs/2025/media_14d41706843c52d74184176802e35b74426f51ed9.png?format=png\&optimize=medium\&width=750)

---

### 8.1 Admin Dashboard

**Sections:**

* System status
* Configuration shortcuts
* Audit summary

---

### 8.2 User & Role Management

**Screens:**

* Create engineer
* Assign department
* Assign role
* Add skill tags

**UX Rule:**

* No bulk upload (keeps system controlled)

---

### 8.3 AI Governance Panel

**Configurable items:**

* Confidence threshold
* Category → Department mapping
* Auto-assignment enable/disable

**UX Rule:**

* Each change requires confirmation
* Changes logged

---

### 8.4 Knowledge Base Management

**Features:**

* View resolved tickets
* Approve KB entries
* Edit/remove KB content

---

### 8.5 Audit Logs

**View-only table:**

* Timestamp
* Actor
* Action
* Reason

No delete option.

---

## 9. Status Indicators & UX Language

| Status      | UI Color   | Meaning              |
| ----------- | ---------- | -------------------- |
| OPEN        | Gray       | Newly created        |
| IN_PROGRESS | Blue       | Engineer working     |
| WAITING     | Orange     | User response needed |
| RESOLVED    | Green      | Awaiting closure     |
| CLOSED      | Dark Green | Completed            |

Priority colors:

* Low → Green
* Medium → Orange
* Critical → Red

---

## 10. Error & Edge Case UX

| Scenario            | UX Handling                     |
| ------------------- | ------------------------------- |
| ML confidence low   | “Admin review required” banner  |
| No KB match         | “No similar solution found”     |
| Assignment fallback | “Manual assignment in progress” |
| Permission denied   | Inline message                  |

No silent failures.

---

## 11. Responsiveness & Accessibility

* Desktop-first (enterprise use)
* Keyboard navigation supported
* Clear labels (no icons-only actions)

---

## 12. UI/UX Summary Statement (Use in reviews)

> **The AURA Desk UI is designed around role-based clarity, transparent AI assistance, and deterministic workflows, ensuring usability without obscuring system decisions.**

---

## ✅ UI/UX DESIGN STATUS

| Criteria             | Status |
| -------------------- | ------ |
| Code-editor friendly | ✅      |
| PRD-aligned          | ✅      |
| Industry-realistic   | ✅      |
| MCA-appropriate      | ✅      |
| Explainable AI UX    | ✅      |

---

### Next best steps (recommended)

1️⃣ Convert this into **Figma wireframes**
2️⃣ Generate **component-level UI spec (React)**
3️⃣ Define **API → UI data contracts**

Tell me which one you want next.
