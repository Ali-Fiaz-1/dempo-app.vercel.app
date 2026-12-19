# Settings (/settings)
## What it is for
The setup centre for the whole company: checklist, company details, logo, score rules, camera limits, alerts, webhooks, data retention, the monitoring notice and system health.
## Who sees it
Only the Super Admin has Settings in the menu (under Admin). Others are sent to the Dashboard if they open the address.
### Employee
- Not available to Employees.
### Branch Manager
- Not available to Branch Managers.
### HR Manager
- Not available to HR Managers.
### Super Admin
- Open Settings. There are nine tabs: Setup, Company, Branding, Scoring, Camera rules, Alerts, Other systems, Data & privacy, System status.
- Setup: shows the steps Company profile, Branches, Departments, Shifts, Holidays and Employees with a progress bar. Press a step to open its page. At the end press Mark setup as finished.
- Company: fill Company name (required), Legal name (optional), Contact email, Mobile number, Website, Head office address. Press Save.
- Branding: press Choose logo (PNG, JPG or WebP, up to 200 KB; Remove clears it). Pick one of 8 brand colours. Press Save branding. The logo shows on the sign-in page.
- Scoring: move four sliders (Attendance, Active time, Posture, Tasks). The badge must read Total 100%. Fill Excellent from, Good from, Needs improvement from, Low performer below, Monthly goal (each 1 to 100). Press the Apply from date button, then Save rules. Reset to default fills the standard values (weights 25, 35, 15, 25).
- Scoring, Work out again: press Choose dates (up to 3 months), then Work out again to re-score old days with the rules valid on each day. Rule history lists past rules; the bin icon (Remove) deletes one, except when only one is left.
- Camera rules: Add profile, with Name, optional Description, Neck forward, Body lean, Shoulder tilt, Movement limit, Short break after (min), No activity after (min), then the Departments and Positions it covers. A card menu offers Edit, Make default and Delete.
- Alerts: set Inactivity (minutes), Bad posture (minutes in a row), Score drop (points), Repeat limit (minutes), Overwork (minutes after shift), and the switch E-mail critical alerts. Press Save alert settings.
- Other systems (webhooks): press Add, enter Name and Address (https://…), switch New alerts and New Suggestions, press Add. Copy the signing secret now, it is shown once. Use the send icon to send a test call and the bin to delete.
- Data & privacy: set How long data is kept with the slider (30 to 1095 days) and press Save retention. Edit the Monitoring notice and press Save notice, or Use the default text.
- System status: press Refresh to see the Database, the Five-minute job, the Nightly job, services (Email, Push notifications, AI service, Error tracking) and recent errors with their codes.
## Tips and common problems
- Scoring Save rules is greyed out: the four weights must add up to exactly 100. Change the sliders until the total is 100.
- "Bands, limit and goal must be numbers from 1 to 100.": correct the five number fields.
- "Enter the company name.": the company name needs at least 2 letters.
- "The logo is larger than 200 KB. Use a smaller image.": pick a smaller PNG, JPG or WebP.
- Do new score rules change old scores? No. They apply from the date you choose. Old days change only when you press Work out again.
- "Choose a range of at most 3 months.": pick a shorter date range.
- Alert fields show "Use whole numbers: 1 to 240 for each limit.": limits are Inactivity 1 to 240, Bad posture 1 to 240, Score drop 1 to 100, Repeat limit 1 to 1440, Overwork 0 to 480.
- AI profile errors: "No activity must come after Short break (more minutes).", "A profile with that name already exists.", "The position is already in the profile '...'. Remove it there first." A position can be in only one profile. The default profile cannot be deleted; make another profile the default first.
- "A webhook address must start with https://", "That address could not be found." or "That address is not a public server.": use a public https address.
- I lost the webhook signing secret: it is shown only once. Delete the webhook and add it again.
- Changing the monitoring notice does not ask people who already accepted it again.
- Retention deletes detailed minute results, audit entries and read notifications older than the days set. Daily totals stay.
- Email shows "Not set up" in System status: set-password and reset links are only written to the server log until email is set up.
- A person sees an error code: find the same code under System status, Errors.
