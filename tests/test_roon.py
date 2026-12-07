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


def _fake_roon(action_titles=("Play Now", "Add Next", "Queue", "Start Radio")):
    """Cliente Roon sin red: cada pista ofrece `action_titles` y se registran las acciones ejecutadas."""
    import threading

    c = RoonClient.__new__(RoonClient)
    c._browse_lock = threading.Lock()
    c._play_generation = 0
    c.player_name = "MyFlac"
    c.get_target_zone_id = lambda: "zone-1"
    executed = []

    def navigate(_hierarchy, _session, path):
        track = path[0]
        items = [{"hint": "action", "item_key": f"{track}|{t}", "title": t} for t in action_titles]
        return {"list": {"level": 3}}, items

    def browse(req):
        executed.append(req["item_key"])
        return {}

    c._navigate_any_path_unlocked = navigate
    c._browse = browse
    return c, executed


def test_play_from_here_plays_track_then_adds_the_rest_in_album_order():
    """Doble clic en la 2.ª pista: suena ya y detrás quedan la 3.ª y la 4.ª, en ese orden."""
    c, executed = _fake_roon()
    c.play_roon_from_here(["t2", "t3", "t4"])
    # «Add Next» se inserta justo tras la que suena: se añaden en orden inverso
    assert executed == ["t2|Play Now", "t4|Add Next", "t3|Add Next"]


def test_play_from_here_uses_native_action_when_roon_offers_it():
    c, executed = _fake_roon(("Play Now", "Play From Here", "Add Next", "Queue"))
    c.play_roon_from_here(["t2", "t3", "t4"])
    assert executed == ["t2|Play From Here"]


def test_play_from_here_never_queues_and_stops_when_a_newer_play_arrives():
    c, executed = _fake_roon()
    real_browse = c._browse

    def browse(req):
        real_browse(req)
        if req["item_key"] == "t5|Add Next":
            c._play_generation += 1  # el usuario ha hecho doble clic en otra canción
        return {}

    c._browse = browse
    c.play_roon_from_here(["t1", "t2", "t3", "t4", "t5"])
    assert executed == ["t1|Play Now", "t5|Add Next"]
    assert not any(k.endswith("|Queue") for k in executed)
