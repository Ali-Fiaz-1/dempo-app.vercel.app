# Activity history (/audit)
## What it is for
A read-only list of who did what and when: sign-ins, user changes, edits, screen and webcam views, camera views and more.
## Who sees it
Only the Super Admin has Activity history in the menu (under Admin). Others are sent to the Dashboard if they open the address.
### Employee
- Not available to Employees.
### Branch Manager
- Not available to Branch Managers.
### HR Manager
- Not available to HR Managers.
### Super Admin
- Open Activity history. The header shows the total number of entries. The newest are first, 25 per page.
- Each entry shows the date and time, the action name in bold (for example login_success), who did it (email, or System), the thing it was done to, the IP address, and a few details.
- To filter, type an action name in "Filter by action, e.g. login" and press Enter. The name must match exactly, for example login_failed.
- Use the left and right arrows at the bottom right to change page. The text shows "Page N of M".
- Clear the filter box and press Enter to see everything again.
- You cannot edit or delete entries.
## Tips and common problems
- Which action names can I search for? Examples: login_success, login_failed, logout, password_changed, mfa_enabled, view_requested, view_accepted, view_declined, view_ended, camera_live_view, camera_created, camera_deleted, settings_updated, score_rule_saved, scores_recalculated, user_created, user_activated, role_updated, report_exported, employee_data_exported, employee_erased, job_tick, job_nightly.
- I typed part of a name and got nothing: the filter needs the full action name, not a part.
- It says No entries, Nothing matches this filter: check the spelling, or clear the box.
- Who watched an employee's screen? Search view_requested. The details show the kind (screen or webcam) and the employee.
- Did the nightly job run? Search job_nightly. A failed run shows a name ending in _failed with the reason.
- Why do old entries disappear? The nightly clean-up deletes entries older than the retention days set in Settings, Data & privacy.
- Is the log visible to managers? No. Only the Super Admin can open it.
