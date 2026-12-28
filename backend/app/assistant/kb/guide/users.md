# Accounts & access (/users)
## What it is for
This page lists the accounts that can sign in and lets authorised people add accounts, deactivate them and reset two-step sign-in. The Super Admin can also choose what each role is allowed to do.
## Who sees it
HR Managers and Super Admins. HR Managers see only the Accounts tab and can work with Employee accounts only. The Super Admin also sees the "Roles & what they can do" tab. Employees and Branch Managers do not see this page.
### Employee
- Not available to Employees.
### Branch Manager
- Not available to Branch Managers.
### HR Manager
- Open Accounts & access. Use "Search name or email", the Role filter (All roles or one role) and the Status filter (All, Active, Deactivated). Use the arrows at the bottom to change page.
- Each row shows the name, email, last sign-in, role, branch, a status chip, and a "2-step" badge if two-step sign-in is on.
- Add an account: click Add account. Fill Full name, Work email, Mobile number (optional), Role (only Employee is offered) and Branch. You may type a "Temporary password" or leave it empty. Click "Create & invite". DEMPO then shows the temporary password once: give it to the person yourself. An activation link is e-mailed, which works once, for 24 hours, only for that e-mail address. The person opens it, enters the temporary password, chooses their own password and connects Google Authenticator. Every later sign-in asks for a 6-digit code.
- Edit an account: click the three-dot menu on the row, then Edit, then Save.
- Deactivate: three-dot menu, then Deactivate. The person is signed out everywhere. Choose Reactivate to let them in again.
- "Resend activation link" and "New temporary password + link" show for people who have not activated their account yet (the link expires after 24 hours).
- You cannot turn off two-step sign-in. Ask the Super Admin.
### Super Admin
- Everything the HR Manager can do, but for all roles. In Add account you can choose any role. A Super Admin account has no branch.
- Accounts tab, three-dot menu: Turn off two-step sign-in (for a person who lost their phone). Confirm with Turn off. The person is signed out everywhere and can sign in with the password alone until they turn it on again.
- Roles & what they can do tab: pick a role on the left. Switch permissions on or off with the chips. Choose the reach with the buttons All branches, Own branch or Own records. Click Save changes. People with that role get the change at their next sign-in.
- New role: click New role, type a Role name and click Create. Then set its permissions. A custom role can be deleted with Delete role when nobody uses it.
## Tips and common problems
- I get "An account with this email already exists.": that email is already used. Search for the person.
- I get "A branch is required for this role." or "Choose a branch.": pick a Branch (every role except Super Admin needs one).
- I get "You can only create Employee accounts." or "You can only change Employee accounts.": HR Managers can only work with Employee accounts. Ask a Super Admin.
- I get "You cannot deactivate or reactivate your own account." or "You cannot change your own role.": ask another Super Admin. The last Super Admin cannot be deactivated.
- I cannot turn off two-step sign-in for myself here: the message says "Use your recovery codes or Turn off in your profile for your own account."
- The new person got no email: the message "Email is not set up yet, so the link is only in the server log." means email sending is not configured. Tell your Super Admin.
- A link expired: open the three-dot menu and click "Resend set-password email".
- I cannot save Super Admin permissions: the Super Admin role is locked and always has every permission. The name and scope of built-in roles cannot be changed either.
- I cannot delete a role: built-in roles cannot be deleted, and a custom role must have nobody on it. Move its people to another role first.
- I get "A role with this name already exists.": choose another role name.
