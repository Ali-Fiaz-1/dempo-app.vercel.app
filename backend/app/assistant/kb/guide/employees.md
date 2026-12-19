# Employees (/employees)
## What it is for
The Employees page is the list of everyone who works in the company. You can search, filter, open a profile, add people, edit them, keep documents and import many people at once.
## Who sees it
Branch Managers, HR Managers and Super Admins can open it. Branch Managers can only look. HR Managers and Super Admins can also add, edit, import, upload documents, deactivate and erase. Employees do not see this page in the menu.
### Employee
- Not available to Employees. To see or change your own details, use My profile.
### Branch Manager
- Open Employees in the menu. You see only the people of your own branch. The top line shows how many employees there are in your branch.
- Type in "Search name, ID or email" to find a person. Use the Department and Status filters (Active, On leave, Inactive).
- Click a row to open the profile. The Details tab shows email, phone, branch, department, shift, joined date and more. The CNIC is shown hidden, for example 35202-*******-1.
- The Documents tab lets you see and download files. You cannot upload or delete.
- You do not see the Import and Add employee buttons, and you cannot edit.
### HR Manager
- Open Employees. You see all branches. Use the Branch, Department and Status filters, and "Rows per page" (10, 25 or 50) at the bottom to change how many people show.
- Add one person: click Add employee. Fill Full name and Email (both needed) and Branch (needed). Optional fields are Mobile number, Position, Monthly salary (Rs), Department, Shift, Status, Joining date, Date of birth, Gender, CNIC and Address. Click Add employee to save.
- Edit a person: click the row, then Edit, change the fields and click Save changes. Leave CNIC empty to keep the saved one.
- Deactivate a person who has left: Edit, set Status to Inactive, then Save changes.
- Documents tab: click Upload document, choose a PDF, JPG or PNG, type a Title and click Upload. Use the download arrow to save a file and the bin icon to delete it.
- Photo: in the profile click the camera icon, then Choose a photo or Remove the photo.
- Data: in the profile click the shield icon. "Download all data (JSON)" saves everything held about the person. "Erase personal data…" removes their personal details for good.
- Import many people: click Import, then Download sample file. Fill the file, click Choose file, check the list of rows, then click "Import N employees".
### Super Admin
- Can do everything the HR Manager can do, in all branches.
- During import, after the check passes, you can tick "Also create an account for each person and email a set-password link". HR Managers see this tick box too.
## Tips and common problems
- I cannot see the Add employee or Import buttons: only HR Managers and Super Admins have them. Branch Managers can only view.
- I get "An employee with this email already exists.": every employee needs a different email. Check the list for the person first.
- I get "This branch is deactivated and cannot receive new employees.": pick an active branch.
- I get "Department does not belong to the selected branch." or the same for Shift: change Branch first, then pick the department and shift again.
- The CNIC shows stars: only HR, Super Admin and the person themselves can see the full number. Branch Managers see it hidden.
- Where do I see the salary? The Monthly salary (Rs) field is in the Add and Edit form. It is shown only to HR, Super Admin and the person (in My Wallet). Branch Managers never see it.
- My document upload fails: only PDF, JPG or PNG up to 10 MB are allowed, and one employee can have at most 50 documents.
- My photo is refused: choose a PNG, JPG or WebP picture. The app makes it small by itself.
- My import file is refused: use .csv or .xlsx, up to 2 MB and up to 1000 rows. Name, email and branch are needed in every row. Write the branch as its code (for example LHR) or its name. Dates must look like 2026-01-31.
- The Import button stays grey: at least one row has an error. Fix the rows shown in red and choose the file again. Nothing is saved until all rows are correct.
- I cannot erase a person: they must be deactivated first (Status Inactive). Type the employee code to confirm. Attendance, leave and score numbers stay under "Former employee". It cannot be undone. A Super Admin account cannot be erased here.
- I get "Type the employee code to confirm.": type the code exactly as shown in the profile under the name.
- The employee list is empty: clear the search and set filters to All. The message is "No employees match these filters."
