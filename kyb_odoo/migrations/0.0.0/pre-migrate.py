# -*- coding: utf-8 -*-
import importlib
import logging
import os
import re
import sys
from odoo import models, release
from odoo.modules import module as odoo_module

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """
    Hot-reload kyb_odoo Python models during in-place module upgrades
    so 1-click upgrades (action_upgrade_kyb_module / button_immediate_upgrade)
    apply Python code changes immediately in memory without requiring a server restart.
    """
    try:
        cr.execute(
            """
            SELECT data_type
            FROM information_schema.columns
            WHERE table_name = 'res_config_settings'
              AND column_name = 'kyb_last_telemetry_sync'
            """
        )
        row = cr.fetchone()
        if row and row[0] and row[0].lower().startswith("timestamp"):
            cr.execute(
                """
                ALTER TABLE res_config_settings
                ALTER COLUMN kyb_last_telemetry_sync
                TYPE character varying
                USING kyb_last_telemetry_sync::text
                """
            )
            cr.execute(
                """
                UPDATE ir_model_fields
                SET ttype = 'char'
                WHERE model = 'res.config.settings'
                  AND name = 'kyb_last_telemetry_sync'
                  AND ttype != 'char'
                """
            )
            _logger.info(
                "KYB pre-migrate: migrated res_config_settings.kyb_last_telemetry_sync from %s to varchar",
                row[0],
            )
    except Exception as exc:
        _logger.warning("KYB pre-migrate kyb_last_telemetry_sync check skipped: %s", exc)

    try:
        # 1. Ensure shared bind-mount permissions allow all Odoo containers (uid 100 & 101) to read/write
        addon_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        for root, dirs, files in os.walk(addon_dir):
            for d in dirs:
                try:
                    os.chmod(os.path.join(root, d), 0o777)
                except Exception:
                    pass
            for f in files:
                try:
                    os.chmod(os.path.join(root, f), 0o666)
                except Exception:
                    pass

        # Ensure __manifest__.py on disk has canonical 3-part version so adapt_version() works across shared containers
        manifest_file = os.path.join(addon_dir, "__manifest__.py")
        if os.path.exists(manifest_file):
            try:
                with open(manifest_file, "r", encoding="utf-8") as mf:
                    mf_text = mf.read()
                mf_clean = re.sub(r'"version":\s*"(?:\d+\.\d+\.)?(\d+\.\d+\.\d+)"', r'"version": "\1"', mf_text)
                if mf_clean != mf_text:
                    with open(manifest_file, "w", encoding="utf-8") as mf:
                        mf.write(mf_clean)
            except Exception:
                pass

        # 2. Clear cached manifest dictionaries in odoo.modules.module (@lru_cache)
        for attr_name in dir(odoo_module):
            attr_obj = getattr(odoo_module, attr_name, None)
            if hasattr(attr_obj, "cache_clear"):
                try:
                    attr_obj.cache_clear()
                except Exception:
                    pass

        # 3. Purge cached kyb_odoo model classes in MetaModel.module_to_models (in-place clear!) and sys.modules,
        #    then immediately re-import odoo.addons.kyb_odoo so registry.load(cr, package)
        #    registers only the freshly updated classes in memory.
        candidate_metas = [type(models.Model), getattr(models, "MetaModel", None)]
        try:
            from odoo.orm import models as orm_models
            candidate_metas.append(getattr(orm_models, "MetaModel", None))
        except Exception:
            pass

        mod_map = None
        for mc in candidate_metas:
            if mc is None:
                continue
            mm = getattr(mc, "module_to_models", None)
            if isinstance(mm, dict):
                mod_map = mm
                if "kyb_odoo" in mm and isinstance(mm["kyb_odoo"], list):
                    mm["kyb_odoo"].clear()
                else:
                    mm["kyb_odoo"] = []

        for mod_name in list(sys.modules.keys()):
            if mod_name in ("odoo.addons.kyb_odoo", "kyb_odoo") or mod_name.startswith("odoo.addons.kyb_odoo.") or mod_name.startswith("kyb_odoo."):
                sys.modules.pop(mod_name, None)

        importlib.invalidate_caches()
        importlib.import_module("odoo.addons.kyb_odoo")

        # 4. Refresh package version metadata in caller frame and database
        manifest = odoo_module.load_information_from_description_file("kyb_odoo")
        raw_ver = manifest.get("version") or "2.0.8"
        series = getattr(release, "serie", None) or getattr(release, "major_version", "20.0")
        full_ver = raw_ver if str(raw_ver).startswith(f"{series}.") else f"{series}.{raw_ver}"

        for depth in (1, 2, 3):
            try:
                frame = sys._getframe(depth)
                pkg = frame.f_locals.get("pkg") or frame.f_locals.get("package")
                if pkg is not None:
                    if hasattr(pkg, "data") and isinstance(pkg.data, dict):
                        pkg.data["version"] = full_ver
                    if hasattr(pkg, "installed_version"):
                        pkg.installed_version = full_ver
            except Exception:
                pass

        cr.execute(
            "UPDATE ir_module_module SET latest_version = %s WHERE name = 'kyb_odoo'",
            (full_ver,),
        )
        _logger.info(
            "KYB pre-migrate: hot-reloaded kyb_odoo (%s) into module_to_models (%d models)",
            full_ver,
            len(mod_map.get("kyb_odoo", [])) if isinstance(mod_map, dict) else -1,
        )
    except Exception as exc:
        _logger.warning("KYB pre-migrate hot-reload warning: %s", exc)
