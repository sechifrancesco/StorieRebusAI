"""Test di integrità dei cataloghi JSON e del rilevamento lingua multipiattaforma."""

from __future__ import annotations

import json
from pathlib import Path
from string import Formatter
import tempfile
import unittest
from unittest import mock

from utils import i18n
from utils.pdf_builder import SezioneLibro, VoceGlossario, costruisci_libro_html_e_pdf


def _estrai_placeholder(testo: str) -> set[str]:
    return {
        campo
        for _, campo, _, _ in Formatter().parse(testo)
        if campo is not None
    }


class TestCataloghiJson(unittest.TestCase):
    def test_tutti_i_cataloghi_hanno_le_stesse_chiavi_e_placeholder(self) -> None:
        file_locales = sorted(i18n.LOCALES_DIR.glob("*.json"))
        self.assertGreaterEqual(len(file_locales), 2, "Attesi almeno it.json e en.json")

        cataloghi = {
            p.stem: json.loads(p.read_text(encoding="utf-8"))
            for p in file_locales
        }
        self.assertIn("it", cataloghi)
        self.assertIn("en", cataloghi)

        riferimento = cataloghi["it"]
        for codice, dati in cataloghi.items():
            self.assertEqual(
                set(dati.keys()),
                set(riferimento.keys()),
                f"Chiavi disallineate tra 'it' e '{codice}'",
            )
            for chiave, valore in dati.items():
                self.assertIsInstance(valore, str)
                self.assertTrue(valore.strip(), f"Valore vuoto per {codice}.{chiave}")
                self.assertEqual(
                    _estrai_placeholder(valore),
                    _estrai_placeholder(riferimento[chiave]),
                    f"Placeholder diversi per '{chiave}' in '{codice}'",
                )


class TestRilevamentoLingua(unittest.TestCase):
    def test_normalizza_codice_lingua(self) -> None:
        casi = {
            "it": "it",
            "IT": "it",
            "it_IT.UTF-8": "it",
            "en-US": "en",
            "en_GB@euro": "en",
            "Italian_Italy": "it",
            "English_United States": "en",
            "French_France": "fr",
            "C": None,
            "POSIX": None,
            "": None,
            None: None,
        }
        for ingresso, atteso in casi.items():
            with self.subTest(ingresso=ingresso):
                self.assertEqual(i18n.normalizza_codice_lingua(ingresso), atteso)

    def test_precedenza_cli_su_env_e_os(self) -> None:
        env = {"APP_LANG": "it", "LC_ALL": "it_IT.UTF-8"}
        self.assertEqual(i18n.risolvi_lingua(lingua_cli="EN", env=env), "en")

    def test_precedenza_app_lang_su_posix(self) -> None:
        env = {"APP_LANG": "en", "LC_ALL": "it_IT.UTF-8", "LANG": "it_IT.UTF-8"}
        self.assertEqual(i18n.risolvi_lingua(env=env), "en")

    def test_variabile_language_con_lista_di_fallback(self) -> None:
        env = {"LANGUAGE": "fr_FR:de_DE:en_GB:it_IT"}
        self.assertEqual(i18n.risolvi_lingua(env=env), "en")

    def test_rilevamento_windows_nativo(self) -> None:
        with (
            mock.patch.object(i18n, "_locale_nativo_windows", return_value="en-US"),
            mock.patch("locale.getlocale", return_value=(None, None)),
        ):
            self.assertEqual(i18n.risolvi_lingua(env={}), "en")

    def test_rilevamento_locale_getlocale_windows_crt(self) -> None:
        with (
            mock.patch.object(i18n, "_locale_nativo_windows", return_value=None),
            mock.patch("locale.getlocale", return_value=("English_United States", "1252")),
        ):
            self.assertEqual(i18n.risolvi_lingua(env={}), "en")

    def test_rilevamento_macos_apple_languages(self) -> None:
        with (
            mock.patch.object(i18n.sys, "platform", "darwin"),
            mock.patch.object(i18n, "_locale_nativo_windows", return_value=None),
            mock.patch("locale.getlocale", return_value=(None, None)),
            mock.patch.object(i18n, "_lingue_native_macos", return_value=["ja-JP", "en-US"]),
        ):
            self.assertEqual(i18n.risolvi_lingua(env={"LANG": "C"}), "en")

    def test_fallback_su_default_se_lingua_non_supportata(self) -> None:
        with (
            mock.patch.object(i18n, "_locale_nativo_windows", return_value="ja-JP"),
            mock.patch("locale.getlocale", return_value=("Japanese_Japan", "932")),
        ):
            self.assertEqual(i18n.risolvi_lingua(env={"LANG": "fr_FR.UTF-8"}), "it")

    def test_t_e_t_per_lingua(self) -> None:
        i18n.imposta_lingua("en")
        self.assertEqual(i18n.t("picture_glossary"), "Picture Glossary")
        self.assertEqual(i18n.t_per_lingua("picture_glossary", "it"), "Legenda delle figurine")
        self.assertEqual(i18n.t("chiave_inesistente"), "chiave_inesistente")


class TestLocalizzazioneOutputLibro(unittest.TestCase):
    def test_html_localizzato_e_glossari_per_sezione(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cartella = Path(tmp)
            i18n.imposta_lingua("en")
            sezioni = [
                SezioneLibro(
                    etichetta_sezione=i18n.t("italian_version"),
                    titolo="Storia IT",
                    testo_con_segnaposto="Un piccolo treno.",
                    mappa_icone={},
                    glossario=[],
                    lingua="it",
                ),
                SezioneLibro(
                    etichetta_sezione=i18n.t("english_version"),
                    titolo="Story EN",
                    testo_con_segnaposto="A little train.",
                    mappa_icone={},
                    glossario=[],
                    lingua="en",
                ),
            ]
            html_path, pdf_path = costruisci_libro_html_e_pdf(
                cartella_output=cartella,
                percorso_foto=None,
                sezioni=sezioni,
            )
            contenuto_html = html_path.read_text(encoding="utf-8")
            self.assertTrue(pdf_path.exists())
            self.assertIn('<html lang="en">', contenuto_html)
            self.assertIn("<title>Gianni, Wilson and Pablo&#x27;s Illustrated Book</title>", contenuto_html)
            self.assertIn("<h1>Little Illustrated Book</h1>", contenuto_html)
            self.assertIn("Written by Gianni · Translated by Wilson · Illustrated by Pablo", contenuto_html)
            self.assertIn('<section class="pagina-libro" lang="it">', contenuto_html)
            self.assertIn("<h3>Legenda delle figurine</h3>", contenuto_html)
            self.assertIn('<section class="pagina-libro" lang="en">', contenuto_html)
            self.assertIn("<h3>Picture Glossary</h3>", contenuto_html)


if __name__ == "__main__":
    unittest.main()
