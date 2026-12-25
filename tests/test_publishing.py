from naanum.config import LANGUAGES
from naanum.publishing import make_captions, make_gist
from naanum.stories import Caption


async def test_own_words_count_as_checked_and_translations_do_not(fake):
    captions = await make_captions(fake, "नमस्ते", "hi-IN")
    assert set(captions) == set(LANGUAGES)
    assert captions["hi-IN"] == Caption("नमस्ते", False, True)
    assert captions["ta-IN"] == Caption("[ta-IN] नमस्ते", False, False)


async def test_softened_captions_are_marked_in_every_language(fake):
    assert all(caption.softened for caption in (await make_captions(fake, "नमस्ते", "hi-IN", softened=True)).values())


async def test_gist_is_only_used_for_matching(fake):
    fake.json = {"gist": " They wrote a letter. "}
    assert await make_gist(fake, "I wrote a letter") == "They wrote a letter."


async def test_an_empty_gist_falls_back_to_the_words(fake):
    fake.json = {"gist": ""}
    assert await make_gist(fake, "I wrote a letter") == "I wrote a letter"
