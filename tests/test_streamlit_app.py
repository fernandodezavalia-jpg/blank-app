from streamlit.testing.v1 import AppTest


def test_app_title_matches_template_name():
    app = AppTest.from_file("streamlit_app.py")
    app.run()

    assert app.title[0].value == "🎈 Blank app template"
