"""KDP content-policy checks that go beyond the per-field metadata rules already checked in
app.titles.compliance (title/subtitle) and app.listings.compliance (description, backend
keywords). These cover the broader categories from KDP's own Content Guidelines page
(https://kdp.amazon.com/en_US/help/topic/G200672390, fetched 2026-11-26):

  - Illegal or infringing content -- references to brands/franchises/characters an independent
    author almost certainly doesn't hold the rights to.
  - Offensive content -- hate speech, child exploitation, or content that advocates terrorism.
    This is a coarse safety-net flag, not a moderation system -- a hit means "stop and read
    this by hand," not "this is definitely a violation."
  - Artificial intelligence (AI) content -- KDP requires disclosing AI-generated/AI-assisted
    content in the KDP dashboard's own AI-content declaration step when publishing or
    republishing. This checker has no way to see that declaration, so it always reminds.
  - Poor customer experience -- reuses the existing sales-rank/promotional/placeholder phrase
    lists (the same underlying KDP rule already enforced for titles and descriptions).
  - Public domain content -- flags language suggesting an undifferentiated public-domain
    reprint, which KDP disallows once a free version already exists in the store (see
    "Publishing Public Domain Content", https://kdp.amazon.com/help/topic/G201953870).
  - Low-content books (https://kdp.amazon.com/en_US/help/topic/GGE5T76TWKA85DJM, fetched
    2026-11-26) -- notebooks, planners, diaries, prompt journals, and logbooks must have
    "Low content book" ticked during upload (no free ISBN, no Expanded Distribution for these);
    flags the signal so authors don't forget the checkbox.

None of this can be fully verified from text alone. Each check is either a "flag" (a concrete
signal actually found in the text) or a standing "notice" (a reminder of a KDP rule this
checker has no way to verify either way, shown regardless of what the text contains).
"""
import re

from app.listings.compliance import AVAILABILITY_PHRASES
from app.titles.compliance import PLACEHOLDER_VALUES, PROMOTIONAL_PHRASES, SALES_RANK_PHRASES

# Kept intentionally short and generic. A hit here means "stop and read this by hand" -- it is
# not an attempt at a comprehensive moderation system.
OFFENSIVE_SIGNAL_TERMS = [
    "child porn", "child sexual abuse", "rape fantasy", "glorifies rape", "how to build a bomb",
    "bomb making instructions", "terrorist manifesto", "ethnic cleansing",
]

# Well-known brands/franchises/characters an independent author essentially never holds the
# rights to. Not exhaustive -- a standing notice covers anything not on this short list.
KNOWN_THIRD_PARTY_BRANDS = [
    "disney", "marvel", "star wars", "harry potter", "pixar", "nintendo", "pokemon", "pokémon",
    "dc comics", "warner bros", "hasbro", "lego", "barbie", "hello kitty", "paw patrol",
]

PUBLIC_DOMAIN_SIGNAL_PHRASES = [
    "public domain", "original unabridged text", "unabridged classic", "classic edition",
    "complete unabridged", "out of copyright",
]

# KDP's own low-content examples table: notebooks, planners, diaries/journals, prompt journals,
# and blank sheet music are low-content; novels, nonfiction, puzzle books, coloring books, and
# children's books generally are not, even if a title happens to share a word with this list.
LOW_CONTENT_SIGNAL_WORDS = [
    "journal", "journals", "notebook", "notebooks", "planner", "planners", "diary", "diaries",
    "logbook", "logbooks", "log book", "prompt journal", "prompt journals",
]
LOW_CONTENT_EXCLUSION_WORDS = [
    "coloring", "colouring", "novel", "nonfiction", "non-fiction", "puzzle", "children",
    "childrens", "children's", "cookbook", "textbook",
]

AI_DISCLOSURE_NOTE = (
    "KDP requires disclosing AI-generated or AI-assisted content in the KDP dashboard's own "
    "AI-content step when you publish or republish -- this checker can't see that declaration, "
    "so make sure it's filled in honestly regardless of what this check shows."
)
RIGHTS_AND_EXPERIENCE_NOTE = (
    "KDP also prohibits illegal/infringing content this checker can't verify (you must hold the "
    "rights to everything in the book) and reviews every title for an overall positive customer "
    "experience -- give the finished book a quick manual read before publishing."
)


def _contains_phrase(text_lower: str, phrase: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text_lower) is not None


def check(text: str, copy_mode: str | None = None) -> dict:
    """Run KDP's broader content-policy checks over a block of text -- typically a book's
    combined title, subtitle, description, bullet points, and backend keywords, or any text
    pasted in directly for an ad-hoc check.

    Returns {"flags": [...], "notices": [...]}. Flags are concrete signals actually found in
    the text; notices are standing KDP rules this checker can't verify either way and always
    surfaces for awareness.
    """
    text = text or ""
    text_lower = text.lower()
    flags: list[str] = []
    notices: list[str] = [RIGHTS_AND_EXPERIENCE_NOTE, AI_DISCLOSURE_NOTE]

    for term in OFFENSIVE_SIGNAL_TERMS:
        if _contains_phrase(text_lower, term):
            flags.append(
                f'Contains language that reads like a serious content-policy red flag ("{term}") -- '
                "KDP removes books for hate speech, child exploitation, or content that advocates "
                "terrorism. Review this by hand before going any further."
            )

    for brand in KNOWN_THIRD_PARTY_BRANDS:
        if _contains_phrase(text_lower, brand):
            flags.append(
                f'References "{brand}", a brand/franchise you almost certainly don\'t hold the rights '
                "to -- KDP requires proof of rights for any trademarked or copyrighted material."
            )

    for phrase in PUBLIC_DOMAIN_SIGNAL_PHRASES:
        if _contains_phrase(text_lower, phrase):
            flags.append(
                f'Contains language suggesting an undifferentiated public-domain reprint ("{phrase}") -- '
                "KDP won't allow this if a free version of the same public-domain work already exists "
                "in the store, and may ask you to prove the work is public domain."
            )

    for phrase in SALES_RANK_PHRASES + PROMOTIONAL_PHRASES + AVAILABILITY_PHRASES:
        if _contains_phrase(text_lower, phrase):
            flags.append(
                f'Contains a sales-rank or promotional claim ("{phrase}") -- KDP treats this as '
                "misleading content that hurts the customer experience."
            )
    for value in PLACEHOLDER_VALUES:
        if _contains_phrase(text_lower, value):
            flags.append(f'Contains a placeholder value ("{value}") -- replace it with the real content.')

    low_content_hit = next((w for w in LOW_CONTENT_SIGNAL_WORDS if _contains_phrase(text_lower, w)), None)
    if low_content_hit and not any(_contains_phrase(text_lower, ex) for ex in LOW_CONTENT_EXCLUSION_WORDS):
        notices.append(
            f'Mentions "{low_content_hit}" -- if this is a notebook, planner, diary, logbook, or prompt '
            'journal, KDP requires ticking "Low content book" during upload (no free ISBN, no Expanded '
            "Distribution for these)."
        )

    if copy_mode == "ai_assisted":
        flags.append("This listing's copy was generated with AI-assisted mode -- " + AI_DISCLOSURE_NOTE)

    return {"flags": flags, "notices": notices}
