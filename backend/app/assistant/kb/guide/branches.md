# Branches (/branches)
## What it is for
The Branches page shows the company branches as cards with the number of employees and departments, the manager and the working hours.
## Who sees it
Branch Managers, HR Managers and Super Admins can open it. Only the Super Admin can add, edit, activate or deactivate branches. Employees do not see this page.
### Employee
- Not available to Employees.
### Branch Manager
- Open Branches in the menu. You see only your own branch ("Your branch").
- Click the card to open its details: Code, City, Address, Mobile number, Manager, Working hours, Off days and the list of Departments with the number of employees in each. Click Close when done.
- You cannot change anything here.
### HR Manager
- Open Branches. You see all branches ("All branches of the organisation").
- Type in "Search name, city or code" or use the Status filter (All, Active, Inactive) to find a branch.
- Click a card to see its details. You cannot add or change branches.
### Super Admin
- Open Branches, then search or filter by Status like the HR Manager.
- Add a branch: click Add branch. Fill Branch name, Code and City (all needed). Optional: Address, Mobile number, "Office network (optional)", Check-in method (Button only, Face or button, Face only), working hours (Start and End) and Working days. Click Create.
- Edit a branch: click the three-dot menu on the card, then Edit, change the fields and click Save.
- Deactivate a branch: three-dot menu, then Deactivate, then confirm with Deactivate. To open it again choose Activate in the same menu.
## Tips and common problems
- I do not see the Add branch button or the three-dot menu: only the Super Admin has them.
- I get "A branch with this name or code already exists.": use a different name or code.
- The Code is refused with "2 to 10 characters." or "Letters, digits and - only.": use 2 to 10 letters, digits or dashes, for example LHR.
- I get "Select at least one working day.": tick at least one day under Working days.
- What does the Office network field do? When you fill it, employees can check in and out only from those IP addresses. Write them with commas, for example 203.0.113.0/24, 198.51.100.7. A wrong value gives a message that it is not an IP address or range.
- What does Check-in method do? Button only means a button, Face only means the face camera, Face or button allows both. Face needs each employee to register their face first.
- What happens when I deactivate a branch? It does not accept new employees until it is activated again. Existing records are kept. Adding an employee to it shows "This branch is deactivated and cannot receive new employees."
- The list is empty: the message is "No branches match your search." Clear the search and set Status to All.
