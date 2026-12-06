"""Pruebas unitarias offline de utilidades del cliente Roon y ordenación por año original."""
from myflac.streaming.qobuz_client import QobuzAlbum
from myflac.streaming.roon_client import RoonClient


def test_clean_roon_text():
    assert RoonClient._clean_text("[[12345|Jean-Michel Jarre]]") == "Jean-Michel Jarre"
    assert RoonClient._clean_text("[[1|Duran Duran]] / [[2|Nile Rodgers]]") == "Duran Duran / Nile Rodgers"
    assert RoonClient._clean_text("Plain Artist") == "Plain Artist"


def test_normalize_album_key_and_tokens():
    k1 = RoonClient._normalize_album_key("Oxygène (50th Anniversary Remastered Edition)", strip_editions=True)
    k2 = RoonClient._normalize_album_key("Oxygene - Deluxe Remaster", strip_editions=True)
    assert k1 == "oxygene"
    assert k2 == "oxygene"

    k_teo1 = RoonClient._normalize_album_key("Téo & Téa")
    k_teo2 = RoonClient._normalize_album_key("Téo and Téa")
    assert k_teo1 == k_teo2 == "teo and tea"

    k_vol10 = RoonClient._normalize_album_key("Radiophonie Vol. 10")
    k_vol12 = RoonClient._normalize_album_key("Radiophonie Vol. 12")
    assert RoonClient._num_tokens(k_vol10) == {"10"}
    assert RoonClient._num_tokens(k_vol12) == {"12"}
    assert RoonClient._num_tokens(k_vol10) != RoonClient._num_tokens(k_vol12)

    assert "music" in RoonClient._title_tokens(RoonClient._normalize_album_key("Interior Music"))


def test_get_image_url_includes_jpeg_format():
    c = RoonClient.__new__(RoonClient)
    c.host = "10.0.0.10"
    c.port = 9330
    url = c.get_image_url("abc123key", size=300)
    assert "http://10.0.0.10:9330/api/image/abc123key?" in url
    assert "format=image/jpeg" in url


def test_apply_original_years_from_cached_map():
    c = RoonClient.__new__(RoonClient)
    c._artist_years_cache = {
        "jean michel jarre": {
            "oxygene": "1976",
            "teo and tea": "2007",
            "snapshots from eon": "2019",
            "interior music": "2001",
            "radiophonie 12": "2022",
            "radiophonie 10": "2020",
        }
    }
    albums = [
        QobuzAlbum(
            id="1", title="Oxygène (Remastered)", artist="Jean\u2010Michel Jarre",
            cover_url="", hires=False, maximum_bit_depth=16, maximum_sampling_rate=44.1, genre_id=0, release_date="",
        ),
        QobuzAlbum(
            id="2", title="Téo and Téa", artist="Jean\u2010Michel Jarre",
            cover_url="", hires=False, maximum_bit_depth=16, maximum_sampling_rate=44.1, genre_id=0, release_date="",
        ),
        QobuzAlbum(
            id="3", title='EōN "Snapshots" - Limited Edition', artist="Jean\u2010Michel Jarre",
            cover_url="", hires=False, maximum_bit_depth=16, maximum_sampling_rate=44.1, genre_id=0, release_date="",
        ),
        QobuzAlbum(
            id="4", title="Interior Music", artist="Jean\u2010Michel Jarre",
            cover_url="", hires=False, maximum_bit_depth=16, maximum_sampling_rate=44.1, genre_id=0, release_date="",
        ),
        QobuzAlbum(
            id="5", title="Radiophonie Vol. 10", artist="Jean\u2010Michel Jarre",
            cover_url="", hires=False, maximum_bit_depth=16, maximum_sampling_rate=44.1, genre_id=0, release_date="",
        ),
    ]
    c._apply_original_years(albums, artist_hint="Jean\u2010Michel Jarre")
    assert [a.release_date for a in albums] == ["1976", "2007", "2019", "2001", "2020"]
