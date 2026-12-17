# Requirement traceability (generated 17 Dec 2026)

Every requirement ID from Annex B and where it appears. 'Code' = files in backend/app, app/lib, ai that name the ID; 'Tests' = test files that name it. IDs with 0 tests are checked at the final test (5.4) or by hand and are listed at the end.

| ID | Title | Code | Tests |
|---|---|---|---|
| AGNT-01 | Every night and on demand, at least 10 rules (Annex B.4)     Each of the 10 rules produces | 4 | 0 |
| AGNT-02 |  | 0 | 0 |
| AGNT-03 |  | 3 | 0 |
| AGNT-04 | required. | 1 | 0 |
| AGNT-05 | from aggregated numbers only. If no API key is provided | 4 | 0 |
| ALRT-01 | Alerts reach the open app within 10 seconds of the             Measured on the test enviro | 2 | 1 |
| ALRT-02 | Inactivity alert: when the state is Inactive for 15 minutes    Fires on a test clip and no | 1 | 0 |
| ALRT-03 | Bad-posture alert: Bad posture for 10 minutes in a row         Fires on a test clip. | 0 | 0 |
| ALRT-04 | Score-drop alert: when the live score is 15 points or more     Fires on seeded test data. | 2 | 0 |
| ALRT-05 | Camera-offline alert to Super Admin and the Branch             Fires when a test stream st | 1 | 0 |
| ALRT-06 | Restricted-zone alert to the Branch Manager and Super          Fires on a test clip. | 6 | 0 |
| ALRT-07 | Alert history with filters (type, severity, date, employee)    Filters work; acknowledgeme | 3 | 0 |
| ALRT-08 | Browser push notifications (Web Push) for users who            A push arrives on Chrome (W | 10 | 0 |
| ALRT-09 | Notification centre with All, Unread, Alerts and               Tabs, counter and reminders | 5 | 1 |
| ALRT-10 | A repeated trigger produces one alert. | 3 | 1 |
| ANNC-01 | Super Admin, HR and Branch Managers (own branch)              Only the chosen audience see | 4 | 1 |
| APP-01 | App navigation and shell                PWA-02                Included as PWA | 1 | 0 |
| APP-02 | Live employee dashboard                 DASH-04               Included | 0 | 0 |
| APP-03 | Admin dashboard (desktop)               DASH-01, PWA-01       Included as installed PWA on | 0 | 0 |
| APP-04 | Employee management CRUD                EMPL-01 to EMPL-05    Included | 0 | 0 |
| APP-05 | Notification center and alerts          ALRT-09               Included | 0 | 0 |
| APP-06 | User profile and settings               AUTH-06               Included | 0 | 0 |
| APP-07 | Live camera feed viewer                 CAMR-07               Included | 0 | 0 |
| ATND-01 | Shifts are defined per branch (name, start, end, grace          An assigned shift is used  | 5 | 1 |
| ATND-02 | Automatic attendance: check-in is the first detection of        On the agreed test clips,  | 4 | 1 |
| ATND-03 | Manual attendance: the employee taps Check in / Check           A manual entry shows its l | 4 | 1 |
| ATND-04 | Late arrival is a check-in after shift start plus grace; early  Calculated minutes match a | 0 | 2 |
| ATND-05 | Breaks: absence from the seat zone for 5 minutes or             Break minutes on the test  | 6 | 1 |
| ATND-06 | Entry/Exit zones count people entering and leaving a            Counts on the test clips a | 5 | 1 |
| ATND-07 | Daily attendance summary per branch and a monthly               Each calendar day matches  | 1 | 1 |
| ATND-08 | Super Admin and HR maintain the holiday list per branch         A holiday shows "Holiday"  | 4 | 1 |
| ATND-09 | Leave: the employee requests leave (Annual, Sick or             Request, approval, calenda | 6 | 1 |
| ATND-10 | A working day with no leave, no holiday and no check-in         A test employee with no ch | 3 | 1 |
| ATT-01 | Attendance log (entry/exit) | 0 | 0 |
| ATT-02 | Late arrival calculation | 0 | 0 |
| ATT-03 | Break time tracking | 0 | 0 |
| ATT-04 | Daily attendance summary | 0 | 0 |
| AUTH-01 | Super Admin can create users of any role; HR Manager       Account created, email received | 6 | 1 |
| AUTH-02 | Login with email and password. Sessions use a 15-          Valid login opens the dashboard | 4 | 1 |
| AUTH-03 | Login is allowed only if the user exists, the password is  The 5 cases of the FYP decision | 3 | 1 |
| AUTH-04 | Four roles with the permissions of Section 6, checked on   An Employee calling a manager-o | 1 | 2 |
| AUTH-05 | Password reset by an emailed link that works once and      The link works once; an expired | 7 | 1 |
| AUTH-06 | Users edit their own name, phone, photo and password       Changes are saved and visible a | 5 | 1 |
| AUTH-07 | Audit log records: successful and failed logins, password  Each listed action creates one  | 4 | 0 |
| AUTH-08 | Super Admin and HR can deactivate and reactivate           A deactivated user is refused;  | 2 | 1 |
| AUTH-09 | Passwords have at least 8 characters with upper case,      A weak password is rejected; no | 1 | 2 |
| AUTH-10 | On the Roles screen the Super Admin can change each        A changed permission applies at | 5 | 1 |
| AUTH-11 | On first login an Employee must accept the monitoring       Before acceptance, no posture  | 13 | 2 |
| BRCH-01 | (name, city, address, manager, status). A branch with       selector; a deactivated branch | 3 | 1 |
| BRCH-02 | Branch Manager sees only their own branch.                  branch is not visible. | 2 | 1 |
| BRCH-03 |  | 3 | 0 |
| CAM-01 | Register cameras                      POST-02           Included | 0 | 0 |
| CAM-02 | Zone restriction                      POST-04           Included | 0 | 0 |
| CAM-03 | Camera health status                  ATND-02, ATND-06  Included; identity by seat zone (D | 0 | 0 |
| CAM-04 | Simulated IoT mode                    ATND-05           Included | 3 | 1 |
| CAM-05 | Frame interval config                 SCOR-01           Included | 4 | 1 |
| CAMR-01 | Super Admin registers cameras: name, branch, stream         The camera is saved and a conn | 6 | 1 |
| CAMR-02 | Zones are drawn as polygons on a camera snapshot:           A zone is saved; a restricted- | 3 | 1 |
| CAMR-03 | Camera health is shown as Online, Degraded (frame rate      Stopping a stream shows Offlin | 7 | 1 |
| CAMR-04 | Simulated camera: an uploaded video plays in a loop as      Demo cameras work with the sam | 2 | 0 |
| CAMR-05 | Frame interval is configurable from 1 to 10 seconds per     Changing it changes the analys | 4 | 1 |
| CAMR-06 | Browser webcam mode: after the employee allows              Works over HTTPS in Chrome (Wi | 0 | 0 |
| CAMR-07 | Super Admin and the branch's Manager can watch an IP        The stream plays in the browse | 5 | 1 |
| CAMR-08 | Each Work-seat zone is linked to one employee and each      Assigning a second employee to | 5 | 1 |
| DASH-01 | Admin/Manager dashboard as in the design: total              Every figure matches the unde | 1 | 0 |
| DASH-02 | Employee dashboard: my efficiency, attendance, tasks,        Shows only the logged-in empl | 3 | 1 |
| DASH-03 | HR dashboard: headcount, today's attendance, pending         Figures match records. | 3 | 1 |
| DASH-04 | Live status board: each employee's current state             A change in a test clip appea | 5 | 1 |
| DASH-05 | Productivity-by-hour chart per branch and per employee,      Chart matches the minute-leve | 1 | 0 |
| EMPL-01 | Employee list with search (name, ID, email), filters        Search and filters return the  | 2 | 1 |
| EMPL-02 | Add and edit employee: photo, full name, email, phone,      Required fields and formats ar | 3 | 1 |
| EMPL-03 | Employee profile with tabs Overview, Attendance,            Each tab shows only that emplo | 3 | 0 |
| EMPL-04 | Departments are created per branch (name, head). An         The department filter works in | 2 | 0 |
| EMPL-05 | HR and Super Admin upload documents to an employee          Allowed files upload and downl | 5 | 1 |
| NFR-01 | , NFR-02,        Speed, security, cross-platform         NFR-01, NFR-02, PWA-01 (as PWA) | 0 | 0 |
| NFR-02 | start of a live video and AI summaries are excluded. | 1 | 0 |
| NFR-03 | input validation; limits on login attempts; CNIC stored | 0 | 0 |
| NFR-04 | against the common web risks (OWASP Top 10) checked | 0 | 0 |
| NFR-05 | before delivery. | 4 | 0 |
| NFR-06 |  | 0 | 0 |
| NFR-07 | Supported scale: up to 5 branches, 500 employees, 100      The demo environment runs this  | 0 | 0 |
| NFR-08 | Both are available and show service status. | 1 | 0 |
| POST-01 | People are detected with YOLOv8 in every analysed           On the agreed test clips, a cl | 0 | 0 |
| POST-02 | Pose estimation returns 17 body keypoints with              The overlay is visible in the  | 2 | 0 |
| POST-03 | For each minute the system records posture quality          Agreement with human labels is | 1 | 0 |
| POST-04 | Threshold profiles (Desk, Call centre, Standing/Field) can  Changing a profile changes the | 14 | 2 |
| POST-05 | Detections below confidence 0.5 (configurable) or with      Uncertain minutes do not count | 4 | 0 |
| POST-06 | Posture events are stored with employee, camera, zone,      The event log shows timestampe | 5 | 1 |
| POST-07 | No video or image is stored by default.                     Storage inspection finds no fr | 5 | 0 |
| POST-08 | Posture report per employee: daily average posture          Report numbers match the event | 0 | 0 |
| PWA-01 | The app is served over HTTPS and is installable: Chrome       Installed and opened on one  | 0 | 0 |
| PWA-02 | Responsive layout for phones (360 px and wider), tablets      All screens are usable at 36 | 0 | 0 |
| PWA-03 | The app shell is cached so the app opens quickly.             Offline launch shows the mes | 0 | 0 |
| PWA-04 | Dark theme as in the designs; English only.                   Visual check against the des | 0 | 0 |
| PWA-05 | New versions download in the background and apply on          A new test build is picked u | 0 | 0 |
| PWA-06 | Supported: the latest two versions of Chrome and Edge,        The acceptance checklist is  | 0 | 0 |
| REP-01 | Employee performance trends             REPT-01               Included | 0 | 0 |
| REP-02 | Branch performance comparison           REPT-02               Included | 0 | 0 |
| REP-03 | Top and bottom performer rankings       REPT-03, SCOR-06      Included | 0 | 0 |
| REP-04 | Export reports (PDF and CSV)            REPT-04               Included, plus Excel | 0 | 0 |
| REP-05 | Posture event log viewer                REPT-05               Included | 0 | 0 |
| REPT-01 | Employee performance trends by day, week and month. | 4 | 0 |
| REPT-02 | Branch performance comparison for a chosen period. | 1 | 0 |
| REPT-03 | Top and bottom performer rankings by period and              Entries match POST-06 data. | 0 | 0 |
| REPT-04 | A reports hub with five reports: Employee, Attendance, | 1 | 0 |
| REPT-05 | Posture event log viewer with filters and export. | 4 | 0 |
| SCOR-01 | A daily efficiency score from 0 to 100 per employee from    Recomputing the score by hand  | 3 | 1 |
| SCOR-02 | Super Admin edits the weights (total 100), thresholds       New weights change new scores; | 5 | 0 |
| SCOR-03 | Branch score is the average of that day's employee          Matches a manual average. | 1 | 0 |
| SCOR-04 | Every score has a breakdown: each component's value,        The breakdown is visible to bo | 4 | 0 |
| SCOR-05 | Timing is measured on the test environment. | 2 | 0 |
| SCOR-06 | during a shift. The daily score is final one hour after shift  The order matches the score | 0 | 0 |
| SCOR-07 | month, per branch and company-wide. | 2 | 0 |
| SCOR-08 | Bands: Excellent 85 and above, Good 70 to 84, Needs            zone. | 3 | 1 |
| TASK-01 | High) and up to 5 attachments of 10 MB. | 5 | 1 |
| TASK-02 | Allowed moves work; other moves are | 2 | 0 |
| TASK-03 | manager approves it to Done or returns it to In Progress.   to the task. | 3 | 0 |
| TASK-04 | Overdue tasks are highlighted. The assignee receives a | 3 | 0 |
| TASK-05 | calculated and shown on dashboards, profiles and in the | 4 | 0 |
| URM-01 | Create user accounts                  AUTH-02, AUTH-03  Included | 0 | 0 |
| URM-02 | Secure login (JWT)                    AUTH-05           Included | 0 | 0 |
| URM-03 | Assign roles (RBAC)                   CAMR-01           Included | 0 | 0 |
| URM-04 | Password reset                        CAMR-03           Included | 0 | 0 |
| URM-05 | Audit log events                      CAMR-05           Included | 0 | 0 |

## No automated test names these IDs

AGNT-01, AGNT-02, AGNT-03, AGNT-04, AGNT-05, ALRT-02, ALRT-03, ALRT-04, ALRT-05, ALRT-06, ALRT-07, ALRT-08, APP-01, APP-02, APP-03, APP-04, APP-05, APP-06, APP-07, ATT-01, ATT-02, ATT-03, ATT-04, AUTH-07, BRCH-03, CAM-01, CAM-02, CAM-03, CAMR-04, CAMR-06, DASH-01, DASH-05, EMPL-03, EMPL-04, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, POST-01, POST-02, POST-03, POST-05, POST-07, POST-08, PWA-01, PWA-02, PWA-03, PWA-04, PWA-05, PWA-06, REP-01, REP-02, REP-03, REP-04, REP-05, REPT-01, REPT-02, REPT-03, REPT-04, REPT-05, SCOR-02, SCOR-03, SCOR-04, SCOR-05, SCOR-06, SCOR-07, TASK-02, TASK-03, TASK-04, TASK-05, URM-01, URM-02, URM-03, URM-04, URM-05
