"""Experiment 33.7: which storage window and filter limits fit pico-t's n_ctx 1,024.

The storage window is counted in pico tokens (docs/09 capture window). The prompt
must fit the loaded model's context, so a state cut to W pico tokens is rendered
with the production template and the longest allowed filter, and counted with
pico-t's tokenizer (iOS) and pico's (Mac).

Longest allowed filter: a 300-character question and 10 answers of 60 characters
(docs/20 line 188, docs/07 FilterDefinition limits).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, "/Users/m/repos/current/basal")
from transformers import AutoTokenizer  # noqa: E402
from basal import prompt as basal_prompt  # noqa: E402

SPIKE = Path("/private/tmp/claude-501/-Users-m-repos-current-unpolar-architecture/847aa92e-ec8e-4876-b34d-2a28dd3a92c4/scratchpad/spike")
WINDOWS = (128, 192, 256, 320, 384, 448, 512, 640, 768)
N_CTX_IOS = 1024
QUESTION_CHARS = 300
ANSWER_CHARS = 60
ANSWER_COUNT = 10

# Synthetic states, one per script. Polish and English are the M-2026-11-24
# fixture posts so the rows compare with that record.
STATES = {
    "pl": """Znowu to samo. Mowilismy od poczatku, ze tak sie to skonczy, a oni dalej
udaja, ze nic sie nie stalo. Kazdy, kto ma oczy, widzi, do czego to prowadzi, tylko
nikt nie chce powiedziec tego glosno. Podatki rosna, ceny rosna, a w telewizji
tlumacza nam, ze to przejsciowe i ze trzeba jeszcze chwile poczekac. Ciekawe, ile
razy mozna powtorzyc to samo zdanie, zanim ktos wreszcie zada pytanie, kto na tym
zarabia. Moj sasiad stracil prace w listopadzie i do dzis nie dostal ani zlotowki,
bo urzad twierdzi, ze wniosek byl niekompletny. Napisalem o tym do redakcji, nie
odpowiedzieli. Jesli komus sie wydaje, ze to przypadek, to prosze policzyc, ile
takich spraw bylo w tym roku w naszym wojewodztwie. Udostepnij, zanim usuna.""",
    "en": """Here we go again. We said from the start that it would end like this, and
they still pretend nothing happened. Anyone with eyes can see where this leads, only
nobody wants to say it out loud. Taxes are up, prices are up, and on television they
explain that it is temporary and that we only need to wait a little longer. I wonder
how many times the same sentence can be repeated before somebody finally asks who is
making money out of it. My neighbour lost his job in November and has not received a
single payment, because the office says the application was incomplete.""",
    "uk": """Знову те саме. Ми казали з самого початку, що все так і закінчиться, а вони
й далі вдають, що нічого не сталося. Кожен, хто має очі, бачить, до чого це веде,
тільки ніхто не хоче сказати це вголос. Податки зростають, ціни зростають, а на
телебаченні нам пояснюють, що це тимчасово і треба ще трохи почекати. Цікаво,
скільки разів можна повторити те саме речення, перш ніж хтось нарешті запитає,
хто на цьому заробляє. Мій сусід втратив роботу в листопаді і досі не отримав
жодної копійки, бо установа каже, що заява була неповна.""",
    "zh": """又是同样的事情。我们从一开始就说过会这样结束，而他们仍然装作什么都没有发生。
任何有眼睛的人都能看到这会导致什么，只是没有人愿意大声说出来。税在涨，物价在涨，
而电视上却解释说这是暂时的，我们只需要再等一等。我想知道同一句话可以重复多少次，
才会有人最终问一问究竟是谁在从中赚钱。我的邻居十一月失去了工作，至今没有收到一分钱，
因为办事处说申请不完整。我为此写信给报社，他们没有回复。""",
    "emoji": """😤😤😤 znowu to samo 🙄 mowilismy 🗣️ od poczatku ⏳ ze tak sie to skonczy 💥
a oni dalej udaja 🎭 ze nic sie nie stalo 🤷 kazdy kto ma oczy 👀 widzi do czego to
prowadzi ➡️🔥 tylko nikt nie chce powiedziec tego glosno 🤐 podatki rosna 📈 ceny
rosna 💸 a w telewizji 📺 tlumacza nam ze to przejsciowe 🕰️ udostepnij ↪️ zanim
usuna 🚫 policz ile takich spraw bylo 🧾🧾🧾 w tym roku w naszym wojewodztwie 🗺️""",
}

# The longest allowed filter in each script: a question padded to exactly 300
# characters and ten answers of exactly 60 characters.
QUESTION_SEED = {
    "pl": "Czy ten wpis dzieli ludzi na nas i onych, straszy katastrofa, uzywa jezyka odczlowieczajacego wobec jakiejs grupy, domaga sie natychmiastowej reakcji czytelnika i jednoczesnie reklamuje produkt, usluge albo zbiorke pieniedzy, a przy tym nie podaje zadnych sprawdzalnych faktow ani zrodel informacji?",
    "en": "Does this post divide people into us and them, frighten the reader with catastrophe, use dehumanising language about a group, demand an immediate reaction and at the same time advertise a product, a service or a fundraiser, while giving no verifiable facts and naming no sources at all whatsoever?",
    "uk": "Чи цей запис поділяє людей на нас і них, залякує читача катастрофою, використовує мову, що принижує якусь групу людей, вимагає негайної реакції і водночас рекламує товар, послугу або збір коштів, не наводячи при цьому жодних перевірних фактів та джерел?",
    "zh": "这篇帖子是否把人们分成我们和他们，用灾难来恐吓读者，对某个群体使用非人化的语言，要求读者立即作出反应，同时又在推销产品、服务或募捐，而且没有提供任何可以核实的事实或信息来源，也没有说明作者究竟是谁以及他从中得到什么好处？",
    "emoji": "😤 czy ten wpis 📝 dzieli ludzi 👥 na nas i onych 🙅 straszy katastrofa 🌪️ uzywa jezyka odczlowieczajacego 🗯️ wobec jakiejs grupy 👤 domaga sie reakcji ⚡ i reklamuje 📣 produkt 🛒 usluge 🧾 albo zbiorke 💰 a przy tym nie podaje faktow ❓",
}
ANSWER_SEED = {
    "pl": ["Tak, wyraznie i wprost", "Nie, w zadnym stopniu", "Moze, trudno ocenic",
           "Tylko w czesci wpisu", "Tak, ale cytuje innych", "Nie, to krytyka tego",
           "Tak, bardzo natarczywie", "Nie, ton jest spokojny", "Tak, reklama ukryta",
           "Nie da sie stwierdzic"],
    "en": ["Yes, clearly and directly", "No, not in any degree", "Maybe, hard to judge",
           "Only in part of the post", "Yes, but it quotes others", "No, it criticises that",
           "Yes, very insistently", "No, the tone is calm", "Yes, a hidden advert",
           "It cannot be determined"],
    "uk": ["Так, чітко і прямо", "Ні, жодною мірою", "Можливо, важко оцінити",
           "Лише в частині запису", "Так, але цитує інших", "Ні, це критика цього",
           "Так, дуже настирливо", "Ні, тон спокійний", "Так, прихована реклама",
           "Неможливо встановити"],
    "zh": ["是的，非常明确直接", "不是，完全没有", "也许，很难判断",
           "只在帖子的一部分", "是的，但在引用他人", "不是，这是在批评它",
           "是的，非常急迫", "不是，语气平静", "是的，隐藏的广告",
           "无法确定具体情况"],
    "emoji": ["✅ tak 😤 wyraznie", "❌ nie 🙂 wcale", "🤔 moze 🤷 trudno",
              "➗ tylko w czesci 📄", "📑 tak ale cytuje 🗣️", "🛡️ nie to krytyka 🔍",
              "📣 tak natarczywie ⚡", "😌 nie ton spokojny 🕊️", "🛒 tak reklama ukryta 💸",
              "❓ nie da sie 🤷 orzec"],
}
PAD = {"pl": "x", "en": "x", "uk": "х", "zh": "情", "emoji": "✨"}


def exact_chars(text: str, size: int, pad: str) -> str:
    """The text cut or padded with `pad` to exactly `size` characters."""
    if len(text) >= size:
        return text[:size]
    return text + pad * (size - len(text))


def state_at(tokenizer, text: str, target: int) -> str:
    """The text repeated and cut so that `tokenizer` sees exactly `target` tokens."""
    body = text
    while len(tokenizer(body, add_special_tokens=False).input_ids) < target:
        body = body + "\n" + text
    ids = tokenizer(body, add_special_tokens=False).input_ids[:target]
    cut = tokenizer.decode(ids)
    while len(tokenizer(cut, add_special_tokens=False).input_ids) > target and cut:
        cut = cut[:-1]
    return cut


def main() -> int:
    pico = AutoTokenizer.from_pretrained(str(SPIKE / "models/pico"))
    picot = AutoTokenizer.from_pretrained(str(SPIKE / "models/pico-t"))
    rows, template_rows = [], []

    for name, tok in (("pico", pico), ("pico-t", picot)):
        empty = basal_prompt.render(tok, "", "q", ["A", "B"], fmt=2)
        ids = tok(empty, add_special_tokens=False).input_ids
        template_rows.append(dict(tokenizer=name, template_tokens_with_tiny_filter=len(ids)))

    for script, source in STATES.items():
        question = exact_chars(QUESTION_SEED[script], QUESTION_CHARS, PAD[script])
        answers = [exact_chars(a, ANSWER_CHARS, PAD[script]) for a in ANSWER_SEED[script]][:ANSWER_COUNT]
        assert len(question) == QUESTION_CHARS and all(len(a) == ANSWER_CHARS for a in answers)
        q_pico = len(pico(question, add_special_tokens=False).input_ids)
        q_picot = len(picot(question, add_special_tokens=False).input_ids)
        a_pico = [len(pico(a, add_special_tokens=False).input_ids) for a in answers]
        a_picot = [len(picot(a, add_special_tokens=False).input_ids) for a in answers]

        for window in WINDOWS:
            # The window is counted in pico tokens; the state text is then
            # whatever that many pico tokens of this script's post is.
            state = state_at(pico, source, window)
            state_pico = len(pico(state, add_special_tokens=False).input_ids)
            state_picot = len(picot(state, add_special_tokens=False).input_ids)
            whole_picot = len(picot(basal_prompt.render(picot, state, question, answers, fmt=2),
                                    add_special_tokens=False).input_ids)
            whole_pico = len(pico(basal_prompt.render(pico, state, question, answers, fmt=2),
                                  add_special_tokens=False).input_ids)
            rows.append(dict(
                script=script, window_pico_tokens=window, state_pico_tokens=state_pico,
                state_picot_tokens=state_picot, state_chars=len(state),
                state_inflation=round(state_picot / max(state_pico, 1), 3),
                whole_prompt_picot_tokens=whole_picot, whole_prompt_pico_tokens=whole_pico,
                fits_1024_picot=whole_picot <= N_CTX_IOS,
                question_chars=QUESTION_CHARS, question_pico_tokens=q_pico,
                question_picot_tokens=q_picot,
                question_picot_tokens_per_char=round(q_picot / QUESTION_CHARS, 4),
                answers_picot_tokens_max=max(a_picot), answers_pico_tokens_max=max(a_pico),
                answer_picot_tokens_per_char_max=round(max(a_picot) / ANSWER_CHARS, 4),
                filter_tail_picot_tokens=whole_picot - state_picot,
            ))

    out = SPIKE / "evidence/33-7-prompt-fit.json"
    out.write_text(json.dumps(dict(
        experiment="33.7", n_ctx_ios=N_CTX_IOS, windows=list(WINDOWS),
        question_chars=QUESTION_CHARS, answer_chars=ANSWER_CHARS, answer_count=ANSWER_COUNT,
        templates=template_rows, rows=rows), ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"{'script':6} {'W':>5} {'stat_p':>7} {'stat_pt':>8} {'infl':>5} {'whole_pt':>9} {'fits':>5} {'q_pt':>5} {'a_pt':>5}")
    for row in rows:
        print(f"{row['script']:6} {row['window_pico_tokens']:5} {row['state_pico_tokens']:7} "
              f"{row['state_picot_tokens']:8} {row['state_inflation']:5} "
              f"{row['whole_prompt_picot_tokens']:9} {str(row['fits_1024_picot']):>5} "
              f"{row['question_picot_tokens']:5} {row['answers_picot_tokens_max']:5}")
    print()
    for item in template_rows:
        print(item)
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
