# Paano gamitin ang Coop Ledger

**Live role update verified • 9 December 2026:** Administrator, Bookkeeper, Loan Officer and Member now have separate server-enforced permissions. Online counts: **21 Admin (owner + 20 samples), 20 Bookkeeper, 20 Loan Officer and 20 Member**. Owner credentials and existing financial history are preserved. Local verification: 90 tests and 19 browser checks; all 80 sample logins plus the owner were verified online.

For step-by-step commands, sample inputs, database choices and deployment settings, see the [complete Taglish local setup, testing and deployment guide](LOCAL_SETUP_AND_DEPLOYMENT.md).

**Live workspace:** verified 81 accounts: owner Admin + 20 sample Administrators, 20 Bookkeepers, 20 Loan Officers and 20 Members. All sample accounts can log in online. Private logins are in `Downloads/CoopLedger_Sample_Accounts.txt`; owner login remains in `Downloads/admin-credentials.txt`. Normal fresh local installations start with one Administrator and empty operational records.

## 1. Buksan at mag-login

**Online:** buksan ang [live system](https://elec4-cs21-cooperative-loan.vercel.app). Hindi kailangan ang START.bat o bukas na local terminal. Personal admin mo si **Jit Lee S. Romero**, hiwalay sa 20 fictional sample officers. Gamitin ang updated email/password sa `Downloads/admin-credentials.txt` (copy rin sa ignored `instance/admin-credentials.txt`). Pinalitan na ang dating owner login ayon sa request mo. Hindi kasama ang password file sa public repository o ZIP.

**Local copy:**

1. I-double-click ang **START.bat** sa project folder. Sa unang gamit, kailangan ng internet para sa Python packages. Panatilihing bukas ang terminal.
2. Buksan ang **http://127.0.0.1:5001**.
3. Buksan ang **instance/admin-credentials.txt**. Unang linya: email. Ikalawang linya: password. Sa current workspace, personalized na ang admin mo. Sa fresh ZIP installation, default local email ang `admin@coop.local` at generated ang password.
4. I-type ang email/password, saka pindutin ang **Sign in to workspace**. Gamitin ang **Show** kung gustong makita ang tina-type na password.

Para sa local installation na iyon ang account file. Ang bagong extract ng ZIP na walang dating database ay gagawa ng sariling local password; hindi nito pinapalitan ang cloud password. Hiwalay ang local SQLite records at hosted Turso records. Para sa online presentation, lahat ay dapat gumamit ng parehong live URL.

## 2. Magkahiwalay na user roles

| Account | Gawain |
|---|---|
| **Administrator** | Staff accounts and full oversight; retains the owner account |
| **Bookkeeper** | Register/edit members, share capital, manual payment posting and reports |
| **Loan Officer** | Review/approve/reject applications, loan terms and delinquent reports |
| **Member** | View own capital, applications, schedule, payments and balance; submit loan application |

Magkahiwalay na ang **Bookkeeper** at **Loan Officer** permissions. Bookkeeper ang gumagawa ng member login; Administrator ang gumagawa ng staff login sa **Staff accounts**. Walang public self-registration. Administrator retains full oversight.

## 3. Ang simpleng flow

**Bookkeeper registers member → Member applies → Loan Officer approves → System computes schedule → Bookkeeper posts payment → Balance and reports update.**

Hiwalay na ledger ang share capital. Hindi ito automatic na ibinabawas sa utang.

### Step 1 — Bookkeeper: gumawa ng member

1. Mag-login bilang Bookkeeper (o Administrator). Piliin ang **Members → Register member**.
2. Ilagay ang unique member number, full name, email at **Initial password**. Optional ang phone/address. Kapag may phone number, dapat eksaktong 11 digits; bawal ang letters o symbols.
3. Password: **10–128 characters**. Pindutin ang **Register member**.
4. Ibigay sa member ang kanilang email at initial password. Puwede na silang mag-login.

May **Edit** sa Members page para baguhin ang profile. Puwedeng i-delete lang kung wala pang share capital, application o loan history. Protected ang records na may financial history.

### Step 2 — Bookkeeper: i-record ang share capital kung may hulog

1. Sa **Members**, pindutin ang **Share capital** ng tamang member.
2. Piliin ang contribution/withdrawal. Ilagay ang amount at date; optional ang notes. Automatic ang reference pagkatapos ma-post.
3. I-submit ang entry. Tingnan ang running capital balance.

Hindi puwedeng lumampas ang withdrawal sa dated capital balance o maulit ang reference. Preserved ang entries. Ang share capital ay member equity; ang loan payment ay pambayad sa utang. Magkaiba sila.

### Step 3 — Member: mag-apply ng loan

1. Mag-**Sign out** sa Bookkeeper, saka mag-login gamit ang member email/password.
2. Piliin ang **My applications → Apply for a loan**.
3. Ilagay ang principal, annual interest rate, term in months, start date at purpose. Sariling member record lang ang puwedeng gamitin.
4. Pindutin ang **Calculate estimate** para makita ang monthly estimate. Wala pa itong sine-save na loan.
5. Pindutin ang **Submit application**. Magiging **Pending** ang status.

Annual percentage ang rate: `12` means 12% bawat taon, hindi `0.12`. Bilang ng buwan ang term. Hindi puwedeng future-dated ang active loan start. **Pending = request pa lang; wala pang loan account.**

### Step 4 — Loan Officer: tanggapin o tanggihan ang pending

1. Mag-Sign out sa member, saka mag-login bilang Loan Officer.
2. Pumunta sa **Loan applications**. Nasa itaas ang pending review cards.
3. Basahin ang member, principal at purpose. I-review ang final rate, term at start date.
4. Pindutin ang **Approve loan** para tanggapin. Magiging Approved at gagawa ng **isang linked loan account at schedule**.
5. Para tanggihan, maglagay ng reason sa decision note, saka **Reject application**. Walang loan na gagawin.

**Manual ang approval.** Hindi na puwedeng ulitin ang review ng approved/rejected request. Pindutin ang loan link sa approved row para makita ang account.

### Step 5 — Tingnan ang schedule at balance

Sa **Loan accounts → piliin ang loan**, makikita ang principal, monthly installment, total repayable, recorded payments, contract balance, schedule at payment ledger.

Sa schedule: due date, installment, principal portion, interest portion at principal remaining. First installment: isang buwan pagkatapos ng start date. Fixed monthly reducing-balance ang model; may rounding adjustment kung kailangan sa huling installment.

**Contract balance = total scheduled payments − recorded payments.** Kasama ang scheduled interest. Iba ito sa principal remaining at hindi ito early-settlement quotation. Walang modeled penalties, fees o interest rebates.

### Step 6 — Admin: mag-post ng natanggap na bayad

1. Mag-login bilang Bookkeeper, saka buksan ang tamang loan.
2. Sa **Record a payment**, ilagay ang amount at payment date. Optional ang notes; automatic at unique ang payment reference pagkatapos ma-post.
3. Pindutin ang **Post ledger payment**.
4. Tingnan ang bagong ledger row, total payments at nabawasang balance.

Mag-record lang ng natanggap na bayad. Bawal ang amount na higit sa balance, date bago ang loan start, future date o duplicate reference. Preserved ang posted payments; walang ordinaryong edit/delete. Member ay read-only sa payments. Automatic ang **balance calculation**, hindi ang payment posting.

### Step 7 — Admin: reports

1. Buksan ang **Reports & ledger**.
2. Sa **Delinquent loans**, piliin ang **As-of date**.
3. Tingnan ang unpaid overdue installments, overdue amount, oldest unpaid due date, days past due at aging group.
4. I-download ang CSV kung kailangan.

Overdue lang ang unpaid installment na due **bago** sa cutoff. Hindi pa overdue ang due-today. Payments hanggang cutoff lang ang kasama sa historical report. Kapag walang overdue, tama lang na blanko ang report.

## 4. Paano mag-logout

Pindutin ang **Sign out** sa navigation, sa ilalim ng profile. Babalik sa login page. Sa phone, mag-scroll sa navigation kung kailangan.

Mag-Sign out bago magpalit ng account sa iisang browser. Puwede ring magkahiwalay na browser profiles para sa admin/member. Ang pagsara lang ng tab ay hindi Sign out.

## 5. Project tools

Nakatiklop ito para simple ang daily navigation. Para lang sa technical presentation:

- **Processing pipeline:** six-stage CSV processing. Staging records ito; hindi nagdadagdag ng actual member loans/payments.
- **System architecture:** flow at modules.
- **Before / after:** comparison required sa course guide.

**Check holidays** sa loan schedule gives collection-date suggestions with source/fallback label; hindi nito binabago ang contract dates o interest. Nakatago ang optional online test-checkout card kapag walang provider configuration. Manual payment ang normal na flow.

## 6. Common concerns

| Concern | Gawin |
|---|---|
| Blanko ang dashboard | Tama sa clean start. Mag-register ng member at sundan ang flow. |
| Walang member account | Admin muna ang mag-register kasama ang initial password. |
| Hindi ma-approve | Admin dapat; buksan ang Pending card. I-check ang rate, term at date. |
| Hindi ma-delete | May protected history. Huwag burahin ang database para makalusot. |
| Session expired | Refresh; mag-login ulit kung kailangan. |
| Hindi mabuksan ang localhost | Start START.bat at panatilihing bukas ang terminal. |
| Wrong password | I-check ang tamang account file/email. Walang password-recovery screen sa version na ito. |

Nasa **instance/cooperative.db** ang local records. Panatilihin ang buong `instance/`. Huwag itong i-delete para maglinis ng Explorer. Ang dating workspace ay naka-backup sa `instance/backups/`, hindi kasama sa submission ZIP.

## 7. School submission

Implemented at tested ang limang core features. Natugunan na rin online ang **20 sample users bawat role at 20+ records bawat main table**. May 21 admins total dahil pinanatili ang original owner. Checkout fixture rows are SIMULATED; hindi sila actual provider-payment proof.

Explicit one-time preparation ang hosted dataset; hindi ito niloload ulit sa startup. May separate local presentation option din sa [README section 12](README.md#12-database-setup-and-sample-data). Hiwalay ang local at online data. Updated na ang personal admin at sample passwords ayon sa request mo. Nasa private account files sa Downloads ang current details. Natural pero fictional ang sample full names.

Para sa code explanation: [PRESENTATION_GUIDE.md](PRESENTATION_GUIDE.md). Para sa hosting maintenance: [DEPLOYMENT.md](DEPLOYMENT.md). Live na ang public deployment; hindi pa configured ang actual Xendit sandbox checkout. Manual admin payment posting ang normal flow.

## Verified role-specific sample logins

| Role | Hosted example email | Local presentation example |
|---|---|---|
| Owner Administrator | `jitlee@coop.local` | Existing local owner uses its private credential file |
| Sample Administrator | `admin01@coop.example` | `admin@coop.demo` |
| Bookkeeper | `bookkeeper01@coop.example` | `bookkeeper1@coop.demo` |
| Loan Officer | `officer01@coop.example` | `loan_officer1@coop.demo` |
| Member | `member01@coop.example` | `member1@coop.demo` |

Hosted passwords stay in ignored `instance/hosted-sample-credentials.txt`: line 1 Administrator/Loan Officer, line 2 Member, line 3 Bookkeeper. Existing officer passwords are retained when their role changes. Local presentation passwords are in `instance/presentation-credentials.txt` in the same order. Owner password stays separate. Never publish these files.

Administrator: **Staff accounts → name, email, role, initial password → Create staff account**. Bookkeeper/Loan Officer cannot open this page or create staff through the API. Staff can read the portfolio and reports; only Bookkeeper/Admin can post capital/payments and only Loan Officer/Admin can approve or modify loans. Sign out when switching roles.


### Plus/minus sa My Loans

- **+ Loan:** nadadagdag ang principal at full scheduled interest sa contract balance.
- **− Payment:** nababawasan ang balance kapag successfully posted na ang payment.
- **Running balance:** natitirang contract balance pagkatapos ng bawat entry.
- Loan approval ang gumagawa ng loan; pending applications at share capital ay hindi isinasama sa loan balance.
- Kapag nag-error ang connection, puwedeng i-retry ang parehong form submission; hindi ito magdo-double-post. Mag-refresh muna bago baguhin ang na-post nang transaction.
