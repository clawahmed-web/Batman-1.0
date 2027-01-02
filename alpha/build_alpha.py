"""Build a clean source-based BATMAN Windows Alpha, not a frozen EXE."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

EXTRA = (
    'app/core/audio_health.py',
    'app/core/audio_liveness.py',
    'app/core/avatar_asset_catalog.py',
    'app/core/failure_classifier.py',
    'app/core/marketplace.py',
    'app/gui/bidi.py',
    'app/gui/continuity_screen.py',
    'app/gui/marketplace_screen.py',
    'app/gui/people_screen.py',
    'app/core/persona_library.py',
    'app/core/persona_presets.py',
    'app/core/playback_output.py',
    'app/core/reconnect_backoff.py',
    'app/core/reconnect_requests.py',
    'app/core/runtime_shutdown.py',
    'app/core/supervisor_errors.py',
    'app/core/active_profile.py',
    'app/core/agent_hub.py',
    'app/core/agent_runtime.py',
    'app/core/agent_task_board.py',
    'app/core/assistant_dispatch.py',
    'app/core/assistant_profiles.py',
    'app/core/avatar_profiles.py',
    'app/core/avatar_creator_installer.py',
    'app/core/avatar_model_store.py',
    'app/core/avatar_creator_server.py',
    'app/gui/avatar_creator.py',
    'app/dashboard/static/avatar_preview.html',
    'app/dashboard/static/avatar_studio.html',
    'app/dashboard/static/avatar/avatar_real.glb',
    'app/dashboard/static/avatar/draco/DRACOLoader.js',
    'app/dashboard/static/avatar/draco/draco_decoder.js',
    'app/dashboard/static/avatar/draco/draco_decoder.wasm',
    'app/dashboard/static/avatar/draco/draco_wasm_wrapper.js',
    'app/dashboard/static/avatar/skins/skin_young_caucasian_male.jpg',
    'app/dashboard/static/avatar/skins/skin_young_african_male.jpg',
    'app/dashboard/static/avatar/skins/skin_middleage_caucasian_male.jpg',
    'app/dashboard/static/avatar/skins/skin_old_african_male.jpg',
    'app/core/permissions.py',
    'app/core/profile_editor.py',
    'app/core/profile_voice_store.py',
    'app/core/runtime_identity.py',
    'app/core/task_history_store.py',
    'app/gui/agent_tasks.py',
    'app/profile_cli.py',
    'app/core/assistant_conversations.py',
    'app/core/assistant_memory_quota.py',
    'app/core/assistant_memory_roots.py',
    'app/core/assistant_session_store.py',
    'app/core/assistant_sessions.py',
    'app/core/avatar_backup_archive.py',
    'app/core/avatar_model_restore.py',
    'app/core/conversation_archive.py',
    'app/core/memory_export.py',
    'app/core/path_safety.py',
    'app/core/profile_asset_export.py',
    'app/core/profile_asset_import.py',
    'app/core/profile_asset_review.py',
    'app/core/profile_lifecycle.py',
    'app/core/profile_removal_status.py',
    'app/core/profile_storage_roots.py',
    'app/core/adult_mode.py',
    'app/core/adult_mode_sessions.py',
    'app/core/adult_mode_appearance.py',
    'app/core/adult_mode_provider.py',
    'app/core/adult_mode_engine.py',
    'app/core/adult_mode_models.py',
    'app/core/adult_mode_hardware.py',
    'app/core/adult_mode_consent.py',
    'app/core/adult_mode_metrics.py',
    'app/core/adult_mode_probe.py',
    'app/core/adult_mode_characters.py',
    'app/core/adult_mode_world.py',
    'app/core/adult_mode_story.py',
    'app/core/adult_mode_memory.py',
    'app/core/adult_mode_turns.py',
    'app/core/adult_mode_modes.py',
    'app/core/adult_mode_crypto.py',
    'app/core/adult_mode_export.py',
    'app/core/adult_mode_repair.py',
    'app/core/adult_mode_storage.py',
    'app/gui/adult_mode_dialog.py',
    'app/gui/adult_mode_lock.py',
    'app/gui/adult_mode_studio.py',
    'app/gui/adult_mode_body.py',
    'app/gui/device_approval.py',
    'app/gui/adult_mode_model_screen.py',
    'app/gui/adult_mode_world_builder.py',
    'app/gui/adult_mode_character_creator.py',
    'app/gui/adult_mode_story_reader.py',
    'app/gui/adult_mode_screens.py',
    'app/core/resource_capabilities.py',
    'app/core/resource_file_access.py',
    'app/core/resource_permission_requests.py',
    'app/core/storage_export.py',
    'app/core/storage_item_transfer.py',
    'app/core/storage_migration.py',
    'app/core/storage_quota.py',
    'app/core/storage_review_audit.py',
    'app/core/storage_settings.py',
    'app/core/task_bundle_delete.py',
    'app/core/task_bundle_export.py',
    'app/core/task_bundle_review.py',
    'app/core/task_storage_roots.py',
    'app/core/unified_storage_inventory.py',
    'app/gui/assistant_conversations.py',
    'app/gui/conversation_archive_dialog.py',
    'app/gui/profile_asset_review_dialog.py',
    'app/gui/storage_review_dialog.py',
    'app/gui/storage_settings_dialog.py',
    'app/gui/task_storage_review_dialog.py',
    'app/providers/tts_edge.py',
    # The installer, its manifest and the rules around it.
    'app/core/install_manifest.py',
    'app/core/installer_consent.py',
    'app/core/installer_parts.py',
    'app/core/installer_repair.py',
    'app/core/installer_update.py',
    'app/core/install_backup.py',
    'app/core/component_update.py',
    'app/core/user_data.py',
    'app/gui/installer_window.py',
    # Security Center: the audit log and the secrets vault.
    'app/core/audit_log.py',
    'app/core/secrets_store.py',
    # Imported by the profile voice settings, and it was missing from the alpha.
    'app/core/profile_language_store.py',
    'app/core/profile_speech_store.py',
    'app/core/profile_voice_gender_store.py',
    'app/core/name_pronunciation.py',
    'app/core/profile_tts_voice_store.py',
    # Offline Mode: the queue that waits for the network, and what works without it.
    'app/core/offline_queue.py',
    'app/core/offline_capabilities.py',
    # Performance: what one feature costs, measured per feature, and Lite Mode.
    'app/core/feature_resources.py',
    'app/core/lite_mode.py',
    # Security Center: what each tool is allowed to touch, and what a URL may carry.
    'app/core/capabilities.py',
    'app/core/transport_security.py',
    # Notifications: priority, quiet hours and channels.
    'app/core/notification_policy.py',
    # Workflow Builder: the workflow itself, checked before it runs.
    'app/core/workflow_model.py',
    # Control Center: one board over assistants, devices, models and resources.
    'app/core/status_board.py',
    # Developer Platform: the plugin manifest and its template.
    'app/core/plugin_sdk.py',
    # Predictive Monitoring: a forecast that says when not to trust it.
    'app/core/trend_forecast.py',
    # Developer Platform: installing a plugin, and taking it out without losing data.
    'app/core/plugin_manager.py',
    # Models: which one answers, and never a cloud model for a private task.
    'app/core/model_router.py',
    'app/core/local_model_backend.py',
    # Freefall: a multi-step task that stops the moment it is told to.
    'app/core/task_plan.py',
    # Assistants: stopping, retrying, and copying settings without a surprise.
    'app/core/assistant_control.py',
    # Vision: what the camera thinks it sees, and how sure it is.
    'app/core/vision_estimates.py',
    # Explicit mode studio: body, outfits, poses, scenes, and the slots the user fills.
    'app/core/adult_mode_studio.py',
    # Freefall: driving mode says less and puts off what can wait.
    'app/core/drive_mode.py',
    # Autonomous tasks: how far the assistant may go on its own, per task.
    'app/core/autonomy.py',
    # One search box, with the mode's own records kept out of it.
    'app/core/universal_search.py',
    # A workspace per project: its own folder, its own conversations.
    'app/core/project_workspace.py',
    # Self-development: read the tree, and never plan work on main.
    'app/core/dev_engine.py',
    # Avatar: a skeleton is checked before the model is trusted.
    'app/core/rig_check.py',
    # Resources: which task gets the machine, and nobody waits for ever.
    'app/core/resource_scheduler.py',
    # Developer platform: tokens, versions, and reports without secrets.
    'app/core/api_auth.py',
    # Self-development: apply a patch on its own branch, and let the tests decide.
    'app/core/dev_apply.py',
    # Self-development: the model writes the change, and a bad one is refused.
    'app/core/dev_propose.py',
    # The machine: what may be done on it, and what must be agreed first.
    'app/core/device_action.py',
    # The loop: problem, proposal, agreement, branch, tests, report.
    'app/core/dev_loop.py',
    # The model the loop asks: the app's own client.
    'app/core/dev_model.py',
    # The person's world as facts with origins, never a guess promoted to a fact.
    'app/core/knowledge_graph.py',
    # The twin: how the app should be, compared with how it is.
    'app/core/digital_twin.py',
    # Backup and rollback: a copy that is checked before it is needed.
    'app/core/state_snapshot.py',
    # The mode locks itself when left, and never opens itself.
    'app/core/adult_mode_autolock.py',
    # Memory that cannot be talked into things.
    'app/core/memory_guard.py',
    # Export, delete, upload, transfer: the person types it out.
    'app/core/sensitive_action.py',
    # Who decides what in a story: their character and the big calls are theirs.
    'app/core/adult_mode_control.py',
    # No prompt, conversation, password or memory text reaches a log or a crash report.
    'app/core/log_guard.py',
    # A private session opens with no tools, and the person opens one at a time.
    'app/core/private_tools.py',
    # Who opened the private mode, who locked it, and who tried to get in.
    'app/core/private_audit.py',
    # The mode's own store: separate folder, sealed records, key from the system.
    'app/core/private_store.py',
    # Memories shown, edited, pinned, exported and deleted per scope - and kept.
    'app/core/memory_view.py',
    # A long history folded down without dropping canon or where it came from.
    'app/core/history_compress.py',
    # Private titles and previews stay out of Normal Mode, notifications and search.
    'app/core/private_visibility.py',
    # An unclear age or agreement stops the scenario instead of reading it generously.
    'app/core/ambiguity_gate.py',
    # No model is fetched or started before the person has seen what it is.
    'app/core/model_consent.py',
    'app/gui/cloud_consent_screen.py',
    # Worlds and sessions picked, exported and removed one at a time, never across.
    'app/core/world_sessions.py',
    # What a task costs and where its data goes - or plainly that the cost is unknown.
    'app/core/cost_privacy.py',
    # Are the answers still good: fixed cases, scored, with regressions named.
    'app/core/quality_eval.py',
    # Carry on from the other device without either side losing work.
    'app/core/continuity.py',
    # More than one person on this machine, with a wall between them.
    'app/core/multi_user.py',
    # Two things that disagree are said out loud, not picked quietly.
    'app/core/conflict_manager.py',
    # The private space screen: where you are, what is there, where the data goes.
    'app/gui/adult_mode_space.py',
    # Text, images, audio and files in one workspace, with nothing invented.
    'app/core/multimodal.py',
    # The avatar file that leaves the studio, and the check on one before it is trusted.
    'app/core/avatar_export.py',
    # A dry run that says what would happen, and does none of it.
    'app/core/plan_preview.py',
    # The character in the corner while result pages open in front of it.
    'app/gui/corner_companion.py',
    # A search answer turned into pages, split where the text already splits.
    'app/core/search_pages.py',
    'app/core/browser_tabs.py',
    'app/core/hud_centre.py',
    'app/gui/audit_screen.py',
    # One dark sheet for the separate screens, so they look like the app they belong to.
    'app/gui/dialog_theme.py',
    'app/gui/conflict_screen.py',
    'app/gui/cost_screen.py',
    'app/gui/workflow_screen.py',
    'app/gui/status_screen.py',
    'app/gui/plugin_admin_screen.py',
    # What a plugin may ask for, and a checker for a plugin folder that changes nothing.
    'app/gui/developer_console.py',
    # Verifying an update bundle and showing its plan, without applying it.
    'app/gui/update_screen.py',
    # Reading a log back and naming the lines that still carry what must not be logged.
    'app/gui/log_check_screen.py',
    # Every standing resource grant, and taking one back.
    'app/gui/permissions_screen.py',
    # Reading an avatar file back and naming what a rig would miss.
    'app/gui/avatar_check_screen.py',
    # The tabs a real browser has open, read from the browser itself.
    'app/gui/browser_tabs_screen.py',
    # Every assistant there is, by name, id and character - read only.
    'app/gui/assistant_list_screen.py',
    'app/gui/machine_screen.py',
    'app/core/machine_spec.py',
    'app/core/connectivity.py',
    # The devices the app actually knows about, for the status board's devices section.
    'app/core/device_registry.py',
    # Copying a stored avatar model out, with its checksum and a record of what it is.
    'app/core/avatar_model_export.py',
    'app/core/notifier.py',
    'app/core/desktop_notify.py',
    'app/core/assistant_settings.py',
    'app/gui/assistant_copy_screen.py',
    'app/gui/avatar_corner.py',
    'app/core/page_qa.py',
    'app/gui/offline_screen.py',
    # Wake the computer by the saved route, and never call a send a wake.
    'app/gui/wake_screen.py',
    'app/core/status_sources.py',
    'app/gui/compress_screen.py',
    'app/gui/quality_screen.py',
    'app/gui/workspace_screen.py',
)
LAUNCHER = r'''@echo off
setlocal
cd /d "%~dp0app"
if not exist "..\.venv\Scripts\python.exe" (
  py -3.12 -m venv "..\.venv" || goto failed
)
"..\.venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
"..\.venv\Scripts\python.exe" main.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo BATMAN failed. See the messages above.
pause
exit /b 1
'''
README = '''BATMAN 1.0 source Alpha — not a frozen EXE.
Extract into a NEW writable folder outside Mark-LVIII. Requires Windows, Python 3.12
with the py launcher, and internet for dependency installation. No MARK installation
is required. Run Launch-BATMAN.cmd. Dependencies are installed in this copy's .venv.
No API keys or user memory are bundled. Model/provider configuration is still needed.
See app/LICENSE for upstream licensing; non-commercial distribution only.
Not Windows-accepted until the launch and feature gates pass.
'''


def allowed_path(value):
    p = PurePosixPath(value)
    if p.is_absolute() or str(p) != value or '..' in p.parts or '\\' in value or not value.startswith('app/'):
        raise ValueError(f'Invalid manifest path: {value}')
    lower = value.lower()
    if p.parts[1] == 'config' and value not in ('app/config/__init__.py', 'app/config/jarvis.ico'):
        raise ValueError(f'Runtime configuration is not a distributable asset: {value}')
    if p.parts[1] == 'memory' and not value.endswith('.py'):
        raise ValueError(f'Runtime memory is not a distributable asset: {value}')
    if any(x in lower for x in ('api_keys', '.env', 'credentials', '__pycache__')):
        raise ValueError(f'Sensitive path: {value}')
    return p


PACKAGED_FOLDERS = (
    'app/actions', 'app/agents', 'app/core', 'app/dashboard', 'app/gui', 'app/memory',
    'app/providers',
)


def unpackaged_modules(root, names):
    """Modules that exist in the tree but would not be in the alpha.

    The alpha's file list is the upstream manifest plus EXTRA, so a new module is
    silently left out until someone remembers to add it - and the smoke run then dies
    on an import that only exists in the source tree. The build refuses to produce a
    zip that leaves a module behind instead.
    """
    root = Path(root)
    missing = []
    for folder in PACKAGED_FOLDERS:
        directory = root / folder
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob('*.py')):
            relative = path.relative_to(root).as_posix()
            if relative not in names:
                missing.append(relative)
    return missing


def build(root, output):
    root = Path(root).resolve()
    output = Path(output).resolve()
    manifest = json.loads((root / 'UPSTREAM_MANIFEST.json').read_text(encoding='utf-8'))
    names = sorted({entry['path'] for entry in manifest['files']} | set(EXTRA))
    if not {'app/main.py', 'app/LICENSE', 'app/requirements.txt'} <= set(names):
        raise ValueError('Incomplete upstream manifest')
    missing = unpackaged_modules(root, set(names))
    if missing:
        raise ValueError(
            'These modules exist in the tree but would be missing from the alpha: '
            + ', '.join(missing)
            + ' - add them to EXTRA, or the smoke install fails on an import the source tree has.'
        )
    payload = {}
    for name in names:
        p = allowed_path(name)
        src = root.joinpath(*p.parts)
        if not src.is_file() or src.is_symlink() or not src.resolve().is_relative_to(root / 'app'):
            raise ValueError(f'Missing or unsafe source: {name}')
        payload[name] = src.read_bytes()
    payload['Launch-BATMAN.cmd'] = LAUNCHER.replace('\n', '\r\n').encode('ascii')
    payload['README-ALPHA.txt'] = README.encode('utf-8')
    checksums = {name: hashlib.sha256(data).hexdigest() for name, data in payload.items()}
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in payload.items():
            archive.writestr(name, data)
        archive.writestr('ALPHA-SHA256.json', json.dumps(checksums, indent=2))
    return output


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default='.')
    parser.add_argument('--output', default='dist/BATMAN-Alpha-source.zip')
    args = parser.parse_args()
    print(build(args.root, args.output))
