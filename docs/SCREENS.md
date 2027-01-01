# الشاشات — كل باب في البرنامج، وإيه اللي وراه

كل شاشة ليها سويت بتحرس اللي جواها، ووركفلو بيشغّل السويت على ويندوز ولينكس. واللي مش في القايمة دي مالوش زرار في الدرج، وحارس `tests/test_p209_039_drawer_wired.py` بيمسك ده.

| الشاشة | بتعمل إيه | السويت | الوركفلو |
| --- | --- | --- | --- |
| `adult_mode_model_screen` | The model screen: what a model is, what the machine can run, and the agreement | `—` | `p208-126-adult-mode-model-screen.yml` |
| `assistant_copy_screen` | Copy one assistant's settings to another, with every difference settled by name first | `test_p209_021_assistant_copy.py` | `assistant-copy-01.yml` |
| `assistant_list_screen` | Every assistant there is - name, id and the character each one speaks in - read only, because creating lives in the header's own dialog | `test_p209_041_assistant_list.py` | `assistant-list-02.yml` |
| `audit_screen` | The screen that shows what the private mode wrote down about itself | `test_p209_003_audit_screen.py` | `audit-02-screen.yml` |
| `browser_tabs_screen` | The tabs the assistant opened in a real browser: what is open, bring one to the front, close one - and it says plainly when no controlled browser is running | `test_p209_046_browser_tabs_screen.py` | `browser-tabs-02.yml` |
| `compress_screen` | Folding a long conversation without losing what it settled | `test_p209_009_compress_screen.py` | `compress-01-screen.yml` |
| `conflict_screen` | Where the interface shows two instructions that tell the assistant opposite things | `test_p209_004_conflict_screen.py` | `conflict-01-screen.yml` |
| `cost_screen` | What the model in use costs and where the words go, said before the question is asked | `test_p209_005_cost_screen.py` | `cost-01-screen.yml` |
| `lock_screen` | gui/lock_screen.py — what covers the window while core/inputlock is held | `—` | `batman-p183-lock-screen-accessibility.yml` |
| `log_check_screen` | Reading a log file back and naming every line that still carries what it must not | `test_p209_036_log_check.py` | `log-check-02.yml` |
| `machine_screen` | What this machine can carry, and every feature that would be switched off, with its reason | `test_p209_018_machine_screen.py` | `machine-01-screen.yml` |
| `offline_screen` | What works without a connection, said before the connection is gone | `test_p209_019_offline_screen.py` | `offline-01-screen.yml` |
| `permissions_screen` | What each assistant has been allowed to touch, and taking it back | `test_p209_037_permissions_screen.py` | `permissions-02-screen.yml` |
| `plugin_admin_screen` | Installing, switching on, switching off and taking out plugins - from the interface | `test_p209_017_plugin_admin.py` | `plugin-admin-01.yml` |
| `quality_screen` | Checking the assistant's last answer against what the person said it must do | `test_p209_011_quality_screen.py` | `quality-01-screen.yml` |
| `status_screen` | The status board, on a screen, built from what the app actually knows | `test_p209_016_status_screen.py` | `status-01-screen.yml` |
| `update_screen` | Checking an update bundle before it lands: what it is, whether it is intact, what it would change | `test_p209_035_update_screen.py` | `update-screen-02.yml` |
| `wake_screen` | Wake the computer from here, and say plainly that "sent" is not "woke" | `test_p209_026_wake_screen.py` | `wake-on-lan-02-screen.yml` |
| `workflow_screen` | Workflows, said in the order they would run - and the truth that nothing runs them | `test_p209_015_workflow_screen.py` | `workflow-01-screen.yml` |
| `workspace_screen` | What is in the workspace: the files the person dropped, listed with what is actually known | `test_p209_012_workspace_screen.py` | `projects-02-screen.yml` |

**الزاوية بقت تقول النتيجة فين:** نافذة الشخصية (`gui/corner_companion.py`) فيها سطر «النتيجة في التاب ٢: …» وزرار «SHOW THE TAB» بيقدّم التاب في المتصفح، والشخصية في مكانها. الويندو بتمرّر السطر لـ`corner.notice()` و`main` بيقولها بعد ما التابات تتفتح.

**قيد على جهاز التطوير:** شاشة «BROWSER TABS» بتقرأ من المتصفح نفسه؛ على جهاز التطوير هنا كروم بيفتح تاب وبيرجع `about:blank` (الصفحة مابتحمّلش أصلًا، حتى مع سيرفر محلي)، فالعناوين مش بتظهر في اللقطات. اللي اتأكد هنا: اللستة بتتقري من المتصفح، و«CLOSE ALL» قفل ٣ تابات وعدّهم. عرض الصفحة نفسها لازم يتأكد على جهاز أحمد.

**شاشتين من غير سويت باسمهم:** `adult_mode_model_screen` بيتغطّى من `tests/test_p208_126_adult_mode_model_screen.py`، و`lock_screen` بيتغطّى من `tests/test_p208_102_adult_mode_lock.py` — الاتنين مش في نمط `test_p209_*` فالسكربت اللي بيولّد الجدول مالقاهمش. والباقي كله ليه سويت ووركفلو.
