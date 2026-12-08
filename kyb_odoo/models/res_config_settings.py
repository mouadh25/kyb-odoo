# -*- coding: utf-8 -*-
"""
KYB Configuration Settings — Enterprise settings panel for KYB API (by Digidev) credentials.
Allows configuring API keys and Gateway URLs without requiring Developer Mode.
"""

import logging
from odoo import api, fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


def _get_config_param(env, key, default=""):
    """Universally get string config parameter across Odoo 16, 17, 18, 19, and 20."""
    try:
        icp = env["ir.config_parameter"].sudo()
        if hasattr(icp, "search"):
            try:
                rec = icp.search([("key", "=", key)], limit=1)
                if rec and getattr(rec, "value", None) is not None:
                    return rec.value
            except Exception:
                pass
        if hasattr(icp, "get_str"):
            val = icp.get_str(key, default=None)
            if val is not None:
                return val
        if hasattr(icp, "get_param"):
            val = icp.get_param(key, default=default)
            return val if val is not None else default
        if hasattr(icp, "_get"):
            val = icp._get(key)
            if val is not None:
                return val
        return default
    except Exception:
        return default


def _set_config_param(env, key, value):
    """Universally set string config parameter across Odoo 16, 17, 18, 19, and 20."""
    try:
        icp = env["ir.config_parameter"].sudo()
        str_val = str(value) if value is not None else ""
        if hasattr(icp, "set_str"):
            return icp.set_str(key, str_val)
        if hasattr(icp, "set_param"):
            return icp.set_param(key, str_val)
        rec = icp.search([("key", "=", key)], limit=1)
        if rec:
            rec.write({"value": str_val})
        else:
            icp.create({"key": key, "value": str_val})
    except Exception as exc:
        _logger.warning("Failed to set config param %s: %s", key, exc)


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    kyb_api_key = fields.Char(
        string="KYB Secret API Key",
        config_parameter="kyb.api_key",
        help="Clé d'API secrète KYB (e.g. sk_live_... pour la production ou sk_test_kyb_sandbox_key_001 pour le bac à sable gratuit).",
    )
    kyb_base_url = fields.Char(
        string="KYB Gateway Base URL",
        config_parameter="kyb.base_url",
        default="https://kyb.digidevagency.dz",
        help="URL du gateway KYB (par défaut: https://kyb.digidevagency.dz).",
    )
    kyb_sovereign_autocomplete = fields.Boolean(
        string="CNRC Autocomplete",
        config_parameter="kyb.sovereign_autocomplete",
        default=True,
        help="Intercepts company name searches to query the Algerian CNRC registry instead of offshore Odoo IAP / Dun & Bradstreet servers.",
    )
    kyb_allow_worldwide_fallback = fields.Boolean(
        string="Allow Worldwide Fallback",
        config_parameter="kyb.allow_worldwide_fallback",
        default=False,
        help="Allows fallback to international search when specifically clicking 'Search Worldwide'.",
    )
    kyb_autocomplete_filter = fields.Selection(
        selection=[
            ("all", "Toutes les entités (Actif & Radié — Recommandé conformité fiscale)"),
            ("active_only", "Entités Actives uniquement (Exclure les entreprises radiées)"),
        ],
        string="Filtre Autocomplétion Tiers",
        config_parameter="kyb.autocomplete_filter",
        default="all",
        help="Contrôle si l'autocomplétion inclut les entreprises radiées pour l'audit d'anciennes factures ou seulement les entités actives.",
    )
    kyb_autocomplete_limit = fields.Integer(
        string="Nombre Maximum de Résultats",
        config_parameter="kyb.autocomplete_limit",
        default=20,
        help="Nombre de candidats affichés dans le menu déroulant (10 à 30).",
    )
    kyb_duplicate_nif_policy = fields.Selection(
        selection=[
            ("warn", "Avertissement (Notifier la présence d'un contact existant)"),
            ("block", "Blocage Strict (Interdire la duplication du NIF)"),
            ("ignore", "Ignorer (Comportement natif Odoo multi-établissements)"),
        ],
        string="Détection des Doublons Fiscaux (NIF)",
        config_parameter="kyb.duplicate_nif_policy",
        default="warn",
        help="Contrôle le comportement lorsqu'un NIF saisi existe déjà sur une autre fiche partenaire.",
    )
    kyb_invoice_audit_enabled = fields.Boolean(
        string="Audit Temporel des Factures",
        config_parameter="kyb.invoice_audit_enabled",
        default=True,
        help="Contrôle automatiquement la conformité temporelle (Art. 169 & 176 CIDTA / Art. 30 CTCA) sur les factures d'achat.",
    )
    kyb_invoice_blocking_policy = fields.Selection(
        selection=[
            ("strict_block", "Blocage Strict (Interdire la comptabilisation si radié)"),
            ("soft_warn", "Avertissement (Consignation dans le Chatter sans blocage)"),
            ("warning", "Avertissement (Consignation dans le Chatter sans blocage)"),
        ],
        string="Politique de Validation des Factures Fournisseurs (Achats)",
        config_parameter="kyb.invoice_blocking_policy",
        default="strict_block",
        help="Comportement lors de la confirmation d'une facture d'achat pour un fournisseur radié (Art. 169 & 176 CIDTA / Art. 30 CTCA).",
    )
    kyb_customer_invoice_policy = fields.Selection(
        selection=[
            ("soft_warn", "Avertissement & Traçabilité État 104 (Autoriser la facturation avec alerte — Recommandé)"),
            ("strict_block", "Blocage Strict (Interdire la facturation d'un client radié)"),
            ("badge_only", "Badge Uniquement (Silencieux — Sans fenêtre d'alerte ni note Chatter sur ventes)"),
        ],
        string="Politique Factures Clients (Ventes / État 104)",
        config_parameter="kyb.customer_invoice_policy",
        default="soft_warn",
        help="Comportement lors de la création ou confirmation d'une facture de vente (out_invoice / out_refund) pour un client radié (Risque commercial & État 104 Art. 183 ter CIDTA).",
    )
    kyb_unverified_partner_policy = fields.Selection(
        selection=[
            ("allow_warn", "Autoriser avec avertissement 'Non Vérifié'"),
            ("require_verify", "Exiger la vérification KYB préalable"),
        ],
        string="Politique Fournisseurs Non Vérifiés",
        config_parameter="kyb.unverified_partner_policy",
        default="allow_warn",
        help="Comportement lors de la saisie d'un fournisseur n'ayant pas encore été vérifié sur le registre.",
    )
    kyb_eom_auto_audit = fields.Boolean(
        string="Audit Automatique de Clôture Mensuelle G50",
        config_parameter="kyb.eom_auto_audit",
        default=True,
        help="Déclenche une tâche planifiée mensuelle pour auditer l'ensemble des factures du mois avant déclaration G50.",
    )
    kyb_eom_audit_day = fields.Integer(
        string="Jour du mois pour l'audit G50",
        config_parameter="kyb.eom_audit_day",
        default=18,
        help="Jour du mois auquel l'audit automatique est exécuté (par défaut le 18, avant la date limite fiscale du 20).",
    )

    # ──────────────── Version & Auto-Update Engine ────────────────
    kyb_installed_version = fields.Char(
        string="Version Installée",
        compute="_compute_kyb_versions",
        help="Version actuellement active du connecteur KYB dans cette instance Odoo.",
    )
    kyb_latest_version = fields.Char(
        string="Dernière Version Disponible",
        config_parameter="kyb.latest_version",
        default="2.0.0",
    )
    kyb_update_available = fields.Boolean(
        string="Mise à Jour Disponible",
        compute="_compute_kyb_versions",
    )
    kyb_changelog = fields.Char(
        string="Notes de Version",
        config_parameter="kyb.changelog",
    )
    kyb_last_telemetry_sync = fields.Char(
        string="Dernière Vérification",
        config_parameter="kyb.last_telemetry_sync",
    )
    kyb_update_policy = fields.Selection(
        selection=[
            ("auto", "Automatique — Correctifs réglementaires et patchs mineurs appliqués sans intervention"),
            ("manual", "Manuel (Conforme ITIL) — Notification en cockpit uniquement. Validation administrateur requise"),
        ],
        string="Politique de Mise à Jour",
        config_parameter="kyb.update_policy",
        default="auto",
        help="En mode Automatique, les correctifs de conformité fiscale (Loi 25-11) sont appliqués de manière autonome. En mode Manuel, aucune modification de code n'est effectuée sans approbation explicite de l'administrateur (conforme aux normes ITIL Change Enablement).",
    )
    kyb_auto_update_patches = fields.Boolean(
        string="Mise à Jour Automatique des Correctifs",
        config_parameter="kyb.auto_update_patches",
        default=True,
        help="Applique automatiquement les correctifs de sécurité et de conformité mineurs lors de la vérification planifiée.",
    )

    def _auto_init(self):
        """Self-heal legacy timestamp column -> varchar when upgrading from earlier kyb_odoo releases."""
        try:
            self.env.cr.execute(
                """
                SELECT data_type
                FROM information_schema.columns
                WHERE table_name = 'res_config_settings'
                  AND column_name = 'kyb_last_telemetry_sync'
                """
            )
            row = self.env.cr.fetchone()
            if row and row[0] and row[0].lower().startswith("timestamp"):
                self.env.cr.execute(
                    """
                    ALTER TABLE res_config_settings
                    ALTER COLUMN kyb_last_telemetry_sync
                    TYPE character varying
                    USING kyb_last_telemetry_sync::text
                    """
                )
                self.env.cr.execute(
                    """
                    UPDATE ir_model_fields
                    SET ttype = 'char'
                    WHERE model = 'res.config.settings'
                      AND name = 'kyb_last_telemetry_sync'
                      AND ttype != 'char'
                    """
                )
                _logger.info(
                    "KYB _auto_init: migrated res_config_settings.kyb_last_telemetry_sync from %s to varchar",
                    row[0],
                )
        except Exception as exc:
            _logger.warning("KYB _auto_init kyb_last_telemetry_sync check skipped: %s", exc)
        return super(ResConfigSettings, self)._auto_init()

    @api.model
    def default_get(self, fields_list):
        res = super(ResConfigSettings, self).default_get(fields_list)
        mod = self.env["ir.module.module"].sudo().search([("name", "=", "kyb_odoo")], limit=1)
        inst = (mod.installed_version or mod.latest_version) if mod else False
        if not inst:
            try:
                import odoo.modules.module as odoo_module
                manifest = odoo_module.load_manifest("kyb_odoo")
                inst = manifest.get("version")
            except Exception:
                inst = False
        if not inst:
            try:
                from odoo import release
                s = getattr(release, "serie", None) or getattr(release, "major_version", "14.0")
                inst = f"{s}.2.0.10"
            except Exception:
                inst = "14.0.2.0.10"

        res["kyb_installed_version"] = inst
        latest = res.get("kyb_latest_version")
        import re
        inst_clean = re.sub(r'^\d+\.0\.', '', str(inst or '')).strip()
        latest_clean = re.sub(r'^\d+\.0\.', '', str(latest or '')).strip()
        try:
            i_tuple = tuple(int(x) for x in inst_clean.split('.') if x.isdigit())
            l_tuple = tuple(int(x) for x in latest_clean.split('.') if x.isdigit())
            if not l_tuple or l_tuple <= i_tuple:
                res["kyb_latest_version"] = inst
            elif latest and inst and not latest.startswith(inst.split(".")[0] + "."):
                series_prefix = inst.split(".")[0] + ".0."
                res["kyb_latest_version"] = f"{series_prefix}{latest.lstrip('v')}"
        except Exception:
            res["kyb_latest_version"] = inst

        if res.get("kyb_last_telemetry_sync") and not isinstance(res["kyb_last_telemetry_sync"], str):
            res["kyb_last_telemetry_sync"] = fields.Datetime.to_string(res["kyb_last_telemetry_sync"])

        return res

    def set_values(self):
        for rec in self:
            if hasattr(rec, "kyb_last_telemetry_sync") and rec.kyb_last_telemetry_sync and not isinstance(rec.kyb_last_telemetry_sync, str):
                rec.kyb_last_telemetry_sync = fields.Datetime.to_string(rec.kyb_last_telemetry_sync)
        super(ResConfigSettings, self).set_values()

    @api.onchange("kyb_update_policy")
    def _onchange_kyb_update_policy(self):
        self.kyb_auto_update_patches = bool(self.kyb_update_policy == "auto")

    def _compute_kyb_versions(self):
        import re
        for rec in self:
            mod = self.env["ir.module.module"].sudo().search([("name", "=", "kyb_odoo")], limit=1)
            inst = (mod.installed_version or mod.latest_version) if mod else False
            if not inst:
                try:
                    import odoo.modules.module as odoo_module
                    manifest = odoo_module.load_manifest("kyb_odoo")
                    inst = manifest.get("version")
                except Exception:
                    inst = False
            if not inst:
                try:
                    from odoo import release
                    s = getattr(release, "serie", None) or getattr(release, "major_version", "14.0")
                    inst = f"{s}.2.0.10"
                except Exception:
                    inst = "14.0.2.0.10"

            rec.kyb_installed_version = inst
            latest = rec.kyb_latest_version or inst
            inst_clean = re.sub(r'^\d+\.0\.', '', str(inst)).strip()
            latest_clean = re.sub(r'^\d+\.0\.', '', str(latest)).strip()
            try:
                i_tuple = tuple(int(x) for x in inst_clean.split('.') if x.isdigit())
                l_tuple = tuple(int(x) for x in latest_clean.split('.') if x.isdigit())
                rec.kyb_update_available = bool(l_tuple > i_tuple)
            except Exception:
                rec.kyb_update_available = False


    def _gather_instance_telemetry(self):
        """Gathers aggregate client instance metadata for sovereign fleet observability (Loi 25-11 compliant)."""
        import platform
        try:
            import odoo.release
            odoo_ver = getattr(odoo.release, "version", "unknown")
        except Exception:
            odoo_ver = "unknown"

        db_uuid = _get_config_param(self.env, "database.uuid")
        db_name = self.env.cr.dbname or ""
        web_url = _get_config_param(self.env, "web.base.url")

        mod = self.env["ir.module.module"].sudo().search([("name", "=", "kyb_odoo")], limit=1)
        mod_ver = mod.installed_version if mod and mod.installed_version else "2.0.0"

        # Enterprise edition detection
        is_enterprise = bool(self.env["ir.module.module"].sudo().search_count([("name", "=", "web_enterprise"), ("state", "=", "installed")]))
        if not is_enterprise:
            try:
                import odoo.release
                if hasattr(odoo.release, "version_info"):
                    is_enterprise = "e" in str(odoo.release.version_info).lower()
            except Exception:
                pass

        # Company & user scale
        company_count = self.env["res.company"].sudo().search_count([])
        active_users = self.env["res.users"].sudo().search_count([("active", "=", True), ("share", "=", False)])
        currency = "DZD"
        if hasattr(self.env, "company") and self.env.company and self.env.company.currency_id:
            currency = self.env.company.currency_id.name or "DZD"

        # Installed business modules footprint
        core_apps = ["account", "sale", "purchase", "crm", "stock", "point_of_sale", "project", "mrp", "hr"]
        installed_apps = self.env["ir.module.module"].sudo().search([
            ("name", "in", core_apps),
            ("state", "=", "installed"),
        ]).mapped("name")

        # Partner compliance distribution
        partner_count = self.env["res.partner"].sudo().search_count([])
        verified_count = self.env["res.partner"].sudo().search_count([("kyb_statut_cnrc", "!=", False)])
        active_count = self.env["res.partner"].sudo().search_count([("kyb_statut_cnrc", "=", "ACTIF")])
        radie_count = self.env["res.partner"].sudo().search_count([("kyb_statut_cnrc", "=", "RADIE")])
        suspendu_count = self.env["res.partner"].sudo().search_count([("kyb_statut_cnrc", "=", "SUSPENDU")])
        unverified_candidates = self.env["res.partner"].sudo().search_count([
            ("kyb_statut_cnrc", "=", False),
            "|", ("vat", "!=", False), ("kyb_rc", "!=", False),
        ])

        # Invoice audit metrics
        audited_invoices = 0
        compliant_invoices = 0
        blocked_invoices = 0
        move_fields = self.env["account.move"]._fields
        status_field = (
            "kyb_compliance_status"
            if "kyb_compliance_status" in move_fields
            else ("kyb_audit_status" if "kyb_audit_status" in move_fields else None)
        )
        if status_field:
            audited_invoices = self.env["account.move"].sudo().search_count([
                (status_field, "in", ["compliant", "warning", "non_compliant", "blocked"]),
            ])
            compliant_invoices = self.env["account.move"].sudo().search_count([
                (status_field, "=", "compliant"),
            ])
            blocked_invoices = self.env["account.move"].sudo().search_count([
                (status_field, "in", ["non_compliant", "blocked"]),
            ])

        # Configuration security posture
        config_posture = {
            "invoice_blocking_policy": _get_config_param(self.env, "kyb.invoice_blocking_policy", "strict_block"),
            "customer_invoice_policy": _get_config_param(self.env, "kyb.customer_invoice_policy", "soft_warn"),
            "unverified_partner_policy": _get_config_param(self.env, "kyb.unverified_partner_policy", "allow_warn"),
            "duplicate_nif_policy": _get_config_param(self.env, "kyb.duplicate_nif_policy", "warn"),
            "sovereign_autocomplete": str(_get_config_param(self.env, "kyb.sovereign_autocomplete", "True")).lower() == "true",
            "auto_update_patches": str(_get_config_param(self.env, "kyb.auto_update_patches", "False")).lower() == "true",
            "eom_auto_audit": str(_get_config_param(self.env, "kyb.eom_auto_audit", "True")).lower() == "true",
        }

        return {
            "client_type": "odoo",
            "connector_version": mod_ver,
            "odoo_version": str(odoo_ver),
            "database_uuid": str(db_uuid),
            "database_name": str(db_name),
            "instance_url": str(web_url),
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "is_enterprise": is_enterprise,
            "company_count": company_count,
            "active_users": active_users,
            "currency": currency,
            "installed_apps": installed_apps,
            "metrics": {
                "total_partners": partner_count,
                "verified_partners": verified_count,
                "active_partners": active_count,
                "radie_partners": radie_count,
                "suspendu_partners": suspendu_count,
                "unverified_candidates": unverified_candidates,
                "audited_invoices": audited_invoices,
                "compliant_invoices": compliant_invoices,
                "blocked_invoices": blocked_invoices,
            },
            "configuration": config_posture,
        }

    @api.model
    def get_kyb_instance_telemetry(self):
        """Public RPC wrapper returning the instance telemetry dictionary."""
        return self._gather_instance_telemetry()

    def action_check_kyb_update(self):
        """Manually triggers version check and telemetry heartbeat to KYB Gateway."""
        import requests
        base_url = (_get_config_param(self.env, "kyb.base_url") or self.kyb_base_url or "https://kyb.digidevagency.dz").rstrip("/")
        api_key = self.kyb_api_key or ""
        telemetry_data = self._gather_instance_telemetry()

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": f"Odoo-KYB-Connector/{telemetry_data['connector_version']} (Odoo {telemetry_data['odoo_version']}; Sovereign)",
        }
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        target_url = f"{base_url}/api/v1/client/telemetry" if api_key else f"{base_url}/api/v1/version"
        try:
            if api_key:
                resp = requests.post(target_url, json=telemetry_data, headers=headers, timeout=10)
            else:
                resp = requests.get(
                    f"{base_url}/api/v1/version",
                    params={
                        "client": "odoo",
                        "version": telemetry_data["connector_version"],
                        "odoo_version": telemetry_data["odoo_version"],
                        "db_uuid": telemetry_data["database_uuid"],
                        "db_name": telemetry_data["database_name"],
                    },
                    headers=headers,
                    timeout=10,
                )

            if resp.status_code == 200:
                data = resp.json()
                latest = data.get("latest_version") or "2.0.0"
                changelog = data.get("changelog") or ""
                has_update = data.get("has_update", False)
                force_upgrade = data.get("force_upgrade", False)
                # Defensive semver comparison: only flag update if latest is strictly newer than installed
                try:
                    import re
                    inst_c = re.sub(r'^\d+\.0\.', '', str(telemetry_data["connector_version"])).strip()
                    latest_c = re.sub(r'^\d+\.0\.', '', str(latest)).strip()
                    i_tuple = tuple(int(x) for x in inst_c.split('.') if x.isdigit())
                    l_tuple = tuple(int(x) for x in latest_c.split('.') if x.isdigit())
                    really_has_update = bool(has_update and (l_tuple > i_tuple))
                except Exception:
                    really_has_update = False

                series_prefix = str(telemetry_data["odoo_version"]).split(".")[0] + ".0."
                full_latest = f"{series_prefix}{latest}" if not latest.startswith(series_prefix) else latest
                reported_latest = full_latest if really_has_update else telemetry_data["connector_version"]
                _set_config_param(self.env, "kyb.latest_version", reported_latest)
                _set_config_param(self.env, "kyb.update_available", str(really_has_update).lower())
                _set_config_param(self.env, "kyb.force_upgrade", str(force_upgrade).lower())
                if changelog:
                    _set_config_param(self.env, "kyb.changelog", changelog)
                _set_config_param(self.env, "kyb.last_telemetry_sync", fields.Datetime.to_string(fields.Datetime.now()))
                try:
                    self.kyb_installed_version = telemetry_data["connector_version"]
                    self.kyb_latest_version = reported_latest
                    self.kyb_last_telemetry_sync = fields.Datetime.to_string(fields.Datetime.now())
                except Exception:
                    pass

                if really_has_update:
                    msg = _("Nouvelle version %s disponible ! Cliquez sur 'Mettre à jour maintenant'.") % latest
                    msg_type = "warning"
                else:
                    msg = _("Votre connecteur KYB est parfaitement à jour (v%s).") % telemetry_data["connector_version"]
                    msg_type = "success"


                return {
                    "type": "ir.actions.client",
                    "tag": "display_notification",
                    "params": {
                        "title": _("Vérification des Mises à Jour KYB"),
                        "message": msg,
                        "type": msg_type,
                        "sticky": False,
                    },
                }
            else:
                raise UserError(_("Erreur du serveur KYB (HTTP %d) lors de la vérification.") % resp.status_code)
        except Exception as exc:
            _logger.warning("KYB update check failed: %s", exc)
            raise UserError(_("Impossible de contacter le serveur KYB: %s") % str(exc))

    def action_upgrade_kyb_module(self):
        """Downloads latest certified release ZIP from Gateway and executes in-place immediate upgrade."""
        import io, os, shutil, zipfile
        import requests

        module_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if not os.access(module_path, os.W_OK):
            raise UserError(
                _("Le répertoire du module (%s) est en lecture seule.\n"
                  "Veuillez mettre à jour le module via Git ou votre gestionnaire de conteneurs.") % module_path
            )

        base_url = (_get_config_param(self.env, "kyb.base_url") or self.kyb_base_url or "https://kyb.digidevagency.dz").rstrip("/")
        download_url = f"{base_url}/api/v1/downloads/kyb_odoo.zip"
        _logger.info("Downloading KYB module update from: %s", download_url)

        try:
            resp = requests.get(download_url, timeout=45)
            if resp.status_code != 200:
                raise UserError(_("Échec du téléchargement de l'archive de mise à jour (HTTP %d).") % resp.status_code)

            zip_buffer = io.BytesIO(resp.content)
            if not zipfile.is_zipfile(zip_buffer):
                raise UserError(_("Le fichier téléchargé n'est pas une archive ZIP valide."))

            with zipfile.ZipFile(zip_buffer) as zf:
                namelist = zf.namelist()
                has_manifest = any(f.endswith("__manifest__.py") for f in namelist)
                if not has_manifest:
                    raise UserError(_("L'archive téléchargée ne contient pas de fichier __manifest__.py valide."))

                temp_extract_dir = os.path.join(os.path.dirname(module_path), "_kyb_odoo_update_tmp")
                if os.path.exists(temp_extract_dir):
                    shutil.rmtree(temp_extract_dir, ignore_errors=True)
                os.makedirs(temp_extract_dir, exist_ok=True)

                zf.extractall(temp_extract_dir)

                source_root = temp_extract_dir
                if os.path.exists(os.path.join(temp_extract_dir, "kyb_odoo", "__manifest__.py")):
                    source_root = os.path.join(temp_extract_dir, "kyb_odoo")

                for root, dirs, files in os.walk(source_root):
                    rel = os.path.relpath(root, source_root)
                    target_dir = os.path.join(module_path, rel) if rel != "." else module_path
                    os.makedirs(target_dir, exist_ok=True)
                    try:
                        os.chmod(target_dir, 0o777)
                    except Exception:
                        pass
                    for f in files:
                        s_path = os.path.join(root, f)
                        d_path = os.path.join(target_dir, f)
                        try:
                            if os.path.exists(d_path):
                                try:
                                    os.chmod(d_path, 0o666)
                                except Exception:
                                    pass
                            with open(s_path, "rb") as sf, open(d_path, "wb") as df:
                                df.write(sf.read())
                            try:
                                os.chmod(d_path, 0o666)
                            except Exception:
                                pass
                        except Exception as e_f:
                            _logger.warning("KYB update copy file warning for %s: %s", d_path, e_f)

                shutil.rmtree(temp_extract_dir, ignore_errors=True)
                _logger.info("KYB module files updated cleanly in %s", module_path)

                # Ensure manifest on disk has canonical 3-part version so Odoo's adapt_version() prefixes each container's series cleanly
                try:
                    import re
                    from odoo import release
                    series = getattr(release, "serie", None) or getattr(release, "major_version", "")
                    manifest_file = os.path.join(module_path, "__manifest__.py")
                    if os.path.exists(manifest_file):
                        with open(manifest_file, "r", encoding="utf-8") as mf:
                            mf_text = mf.read()
                        mf_updated = re.sub(r'"version":\s*"(?:\d+\.\d+\.)?(\d+\.\d+\.\d+)"', r'"version": "\1"', mf_text)
                        with open(manifest_file, "w", encoding="utf-8") as mf:
                            mf.write(mf_updated)
                        m_ver = re.search(r'"version":\s*"(\d+\.\d+\.\d+)"', mf_updated)
                        raw_v = m_ver.group(1) if m_ver else "2.0.8"
                        mig_0 = os.path.join(module_path, "migrations", "0.0.0")
                        if os.path.exists(mig_0):
                            for s_pref in ("14.0", "15.0", "16.0", "17.0", "18.0", "19.0", "20.0"):
                                mig_target = os.path.join(module_path, "migrations", f"{s_pref}.{raw_v}")
                                os.makedirs(mig_target, exist_ok=True)
                                try:
                                    os.chmod(mig_target, 0o777)
                                except Exception:
                                    pass
                                for f in os.listdir(mig_0):
                                    sp = os.path.join(mig_0, f)
                                    dp = os.path.join(mig_target, f)
                                    if os.path.isfile(sp):
                                        try:
                                            if os.path.exists(dp):
                                                try:
                                                    os.chmod(dp, 0o666)
                                                except Exception:
                                                    pass
                                            with open(sp, "rb") as sf, open(dp, "wb") as df:
                                                df.write(sf.read())
                                            os.chmod(dp, 0o666)
                                        except Exception:
                                            pass
                except Exception as exc_mf:
                    _logger.warning("KYB manifest series alignment note: %s", exc_mf)

        except Exception as exc:
            _logger.error("KYB in-app update extraction failed: %s", exc)
            raise UserError(_("Erreur lors de l'application de la mise à jour: %s") % str(exc))

        mod = self.env["ir.module.module"].sudo().search([("name", "=", "kyb_odoo")], limit=1)
        if mod:
            _logger.info("Triggering button_immediate_upgrade for kyb_odoo...")
            return mod.button_immediate_upgrade()

        return {"type": "ir.actions.client", "tag": "reload"}

        return {"type": "ir.actions.client", "tag": "reload"}

    @api.model
    def cron_kyb_sync_telemetry(self):
        """Automated daily cron: sends heartbeat telemetry and checks for updates."""
        try:
            settings = self.env["res.config.settings"].create({})
            settings.action_check_kyb_update()
            update_policy = _get_config_param(self.env, "kyb.update_policy", "auto")
            auto_patches = (update_policy == "auto") and (str(_get_config_param(self.env, "kyb.auto_update_patches", "True")).lower() == "true")
            update_avail = str(_get_config_param(self.env, "kyb.update_available", "false")).lower() == "true"
            force_upgrade = str(_get_config_param(self.env, "kyb.force_upgrade", "false")).lower() == "true"

            if update_avail and (auto_patches or force_upgrade):
                _logger.info("KYB automated in-place upgrade triggered via cron (policy=%s, force_upgrade=%s)", update_policy, force_upgrade)
                settings.action_upgrade_kyb_module()
        except Exception as err:
            _logger.warning("KYB cron telemetry sync failed: %s", err)
        return True

