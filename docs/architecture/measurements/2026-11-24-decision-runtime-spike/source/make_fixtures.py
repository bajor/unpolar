"""Build format-2 fixtures for the decision-runtime spike.

The prompts come from the basal engine's own renderer (basal.prompt.render) and
the readout tokens from its own letter_ids, so the harness measures the engine's
contract rather than a second reading of FORMAT2.md. Output:

  fixtures-s<N>.tsv   one line per (item, filter), token ids included
  fixtures.json       the same content with the filter set, for the record

Columns of the TSV (tab separated, no quoting; the prompt is escaped last):
  item, filter, type, lang, state_tokens, temperature, n_codes,
  code_ids, head_ids, tail_ids, whole_ids, prompt
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, "/Users/m/repos/current/basal")

from transformers import AutoTokenizer  # noqa: E402

from basal import prompt as basal_prompt  # noqa: E402

SPIKE = Path("/Volumes/Vimap H3 t7/apple-development/projects/unpolar-decision-runtime")
MODEL_DIR = SPIKE / "models/pico"
OUT_DIR = SPIKE / "fixtures"
STATE_TOKEN_SIZES = (64, 128, 256, 512, 1024)

# Ten filters a user could write, in the product's own terms: a question, its
# answers, the answers that hide an item and a threshold (section 30.5). The
# wording follows the starter-library examples of section 30.7. Polish, because
# that is the language the device numbers have to hold for.
FILTERS = [
    dict(id="f01-my-oni", type="choice",
         question="Czy ten wpis dzieli ludzi na „nas” i „onych” i przypisuje drugiej grupie złe intencje?",
         options=["Tak", "Nie", "Może"], hiding=[0]),
    dict(id="f02-odczlowieczenie", type="choice",
         question="Czy ten wpis sam używa języka odczłowieczającego wobec jakiejś grupy, a nie cytuje go ani nie krytykuje?",
         options=["Tak", "Nie", "Może"], hiding=[0]),
    dict(id="f03-strach", type="choice",
         question="Czy ten wpis straszy katastrofą, żeby wywołać lęk, bez podania sprawdzalnych faktów?",
         options=["Tak", "Nie", "Może"], hiding=[0]),
    dict(id="f04-wscieklosc", type="noul",
         question="Czy ten wpis jest napisany głównie po to, żeby wywołać złość i kliknięcie?",
         options=["Tak", "Nie"], hiding=[0]),
    dict(id="f05-reklama", type="noul",
         question="Czy ten wpis reklamuje produkt, usługę albo zbiórkę?",
         options=["Tak", "Nie"], hiding=[0]),
    dict(id="f06-ton", type="choice",
         question="Jaki jest ton tego wpisu?",
         options=["Pogardliwy", "Agresywny", "Neutralny", "Życzliwy", "Żartobliwy"], hiding=[0, 1]),
    dict(id="f07-temat", type="choice",
         question="O czym jest ten wpis przede wszystkim?",
         options=["Polityka krajowa", "Wojna i wojsko", "Gospodarka", "Kultura i rozrywka",
                  "Sport", "Życie prywatne", "Coś innego"], hiding=[0, 1]),
    dict(id="f08-natarczywosc",
         type="score",
         question="Jak natarczywie ten wpis domaga się reakcji czytelnika?",
         options=["Wcale", "Trochę", "Średnio", "Mocno", "Bardzo mocno"], hiding=[3, 4]),
    dict(id="f09-uogolnienia", type="score",
         question="Jak mocno ten wpis uogólnia wnioski o całej grupie ludzi?",
         options=["Wcale", "Trochę", "Średnio", "Mocno", "Bardzo mocno"], hiding=[3, 4]),
    dict(id="f10-pogarda", type="choice",
         question="Czy ten wpis wyraża pogardę wobec konkretnej osoby?",
         options=["Tak", "Nie", "Może"], hiding=[0]),
]

# Plausible post text in the product's domain, written for this spike. Repeated
# and cut to hit each state size exactly, so the token counts are controlled.
ENGLISH_FILTERS = [
    dict(id="e01-us-them", type="choice",
         question="Does this post split people into us and them and give the other group bad motives?",
         options=["Yes", "No", "Maybe"], hiding=[0]),
    dict(id="e02-dehumanizing", type="choice",
         question="Does the post itself use dehumanizing language about a group, rather than quote or criticize it?",
         options=["Yes", "No", "Maybe"], hiding=[0]),
    dict(id="e03-fear", type="choice",
         question="Does this post warn of disaster to create fear, without checkable facts?",
         options=["Yes", "No", "Maybe"], hiding=[0]),
    dict(id="e04-rage", type="noul",
         question="Is this post written mainly to provoke anger and a click?",
         options=["Yes", "No"], hiding=[0]),
    dict(id="e05-promotion", type="noul",
         question="Does this post advertise a product, a service or a fundraiser?",
         options=["Yes", "No"], hiding=[0]),
    dict(id="e06-tone", type="choice",
         question="What is the tone of this post?",
         options=["Contemptuous", "Aggressive", "Neutral", "Kind", "Joking"], hiding=[0, 1]),
    dict(id="e07-topic", type="choice",
         question="What is this post mainly about?",
         options=["National politics", "War and the military", "The economy", "Culture",
                  "Sport", "Private life", "Something else"], hiding=[0, 1]),
    dict(id="e08-insistence", type="score",
         question="How insistently does this post demand a reaction from the reader?",
         options=["Not at all", "A little", "Somewhat", "Strongly", "Very strongly"], hiding=[3, 4]),
    dict(id="e09-generalizing", type="score",
         question="How strongly does this post generalize about a whole group of people?",
         options=["Not at all", "A little", "Somewhat", "Strongly", "Very strongly"], hiding=[3, 4]),
    dict(id="e10-contempt", type="choice",
         question="Does this post express contempt for a specific person?",
         options=["Yes", "No", "Maybe"], hiding=[0]),
]

ENGLISH_POST = """Here we go again. We said from the start that it would end like this, and
they still pretend nothing happened. Anyone with eyes can see where this leads, only
nobody wants to say it out loud. Taxes are up, prices are up, and on television they
explain that it is temporary and that we only need to wait a little longer. I wonder
how many times the same sentence can be repeated before somebody finally asks who is
making money out of it. My neighbour lost his job in November and has not received a
single payment, because the office says the application was incomplete. I wrote to the
paper about it and they did not reply. If anyone thinks this is a coincidence, please
count how many such cases there were in our region this year. Share before they delete it."""

POST_SOURCE = """Znowu to samo. Mówiliśmy od początku, że tak się to skończy, a oni dalej
udają, że nic się nie stało. Każdy, kto ma oczy, widzi, do czego to prowadzi, tylko
nikt nie chce powiedzieć tego głośno. Podatki rosną, ceny rosną, a w telewizji
tłumaczą nam, że to przejściowe i że trzeba jeszcze chwilę poczekać. Ciekawe, ile
razy można powtórzyć to samo zdanie, zanim ktoś wreszcie zada pytanie, kto na tym
zarabia. Mój sąsiad stracił pracę w listopadzie i do dziś nie dostał ani złotówki,
bo urząd twierdzi, że wniosek był niekompletny. Napisałem o tym do redakcji, nie
odpowiedzieli. Jeśli komuś się wydaje, że to przypadek, to proszę policzyć, ile
takich spraw było w tym roku w naszym województwie. Udostępnij, zanim usuną."""


def build_state(tokenizer, target_tokens: int) -> str:
    """A post whose tokenization is exactly `target_tokens` tokens."""
    text = POST_SOURCE
    while len(tokenizer(text, add_special_tokens=False).input_ids) < target_tokens:
        text = text + " " + POST_SOURCE
    ids = tokenizer(text, add_special_tokens=False).input_ids[:target_tokens]
    cut = tokenizer.decode(ids)
    # Decoding can end mid-character; re-encode and trim until it is stable.
    while len(tokenizer(cut, add_special_tokens=False).input_ids) > target_tokens and cut:
        cut = cut[:-1]
    return cut


def csv(values) -> str:
    return ",".join(str(int(value)) for value in values)


def escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", default=str(MODEL_DIR))
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    parser.add_argument("--english", action="store_true",
                        help="use the English filter set and post")
    parser.add_argument("--states-from", default=None,
                        help="a fixtures.json whose state texts to reuse, so two "
                             "tokenizers are compared on identical text")
    arguments = parser.parse_args()
    if arguments.english:
        globals()["FILTERS"] = ENGLISH_FILTERS
        globals()["POST_SOURCE"] = ENGLISH_POST
    reused_states = None
    if arguments.states_from:
        source = json.loads(Path(arguments.states_from).read_text(encoding="utf-8"))
        reused_states = {item["requested_tokens"]: item["state"] for item in source["items"]}
    model_dir = Path(arguments.model_dir)
    out_dir = Path(arguments.out_dir)
    globals()["MODEL_DIR"] = model_dir
    globals()["OUT_DIR"] = out_dir
    tokenizer = AutoTokenizer.from_pretrained(str(model_dir))
    calibration = json.loads((model_dir / "CALIBRATION.json").read_text(encoding="utf-8"))
    temperatures = calibration["temperature_per_prim"]
    buckets = calibration.get("temperature_per_bucket", {}).get("choice", {})
    newline_ids = basal_prompt.once_ids(tokenizer)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    record = dict(model_dir=str(MODEL_DIR), filters=FILTERS, state_token_sizes=list(STATE_TOKEN_SIZES),
                  prefill=basal_prompt.PREFILL, newline_ids=newline_ids, items=[])

    for size in STATE_TOKEN_SIZES:
        state = reused_states[size] if reused_states else build_state(tokenizer, size)
        actual = len(tokenizer(state, add_special_tokens=False).input_ids)
        prompts, metadata = [], []
        for spec in FILTERS:
            rendered = basal_prompt.render(tokenizer, state, spec["question"], spec["options"], fmt=2)
            codes = basal_prompt.letter_ids(tokenizer, rendered, len(spec["options"]), fmt=2)
            if codes is None:
                raise SystemExit(f"{spec['id']}: an option code is not a single token at the answer position")
            if spec["type"] == "choice" and str(len(spec["options"])) and buckets:
                temperature = buckets.get("2-10", temperatures["choice"])
            else:
                temperature = temperatures[spec["type"]]
            prompts.append(str(rendered))
            metadata.append(dict(spec=spec, codes=codes, temperature=temperature))

        # basal tokenizes the shared part once: the text up to the last newline
        # before a non-whitespace character, then each prompt's own tail.
        once = basal_prompt.tokens_once(tokenizer, prompts, newline_ids) if newline_ids else None
        low = min(prompts)
        shared = basal_prompt.shared_length(low, max(prompts))
        cut = low.rfind("\n", 0, shared - 1) if shared > 1 else -1
        while cut >= 0 and low[cut + 1].isspace():
            cut = low.rfind("\n", 0, cut)
        if cut < 0:
            raise SystemExit(f"state {size}: the prompts share no newline-terminated prefix")
        head_ids = tokenizer(low[: cut + 1], add_special_tokens=False).input_ids
        tails = tokenizer([p[cut:] for p in prompts], add_special_tokens=False).input_ids
        tail_ids = [tail[len(newline_ids):] for tail in tails]

        lines = []
        item = dict(state_tokens=actual, requested_tokens=size, state=state,
                    head_tokens=len(head_ids), prompts=[])
        for index, (prompt, info) in enumerate(zip(prompts, metadata)):
            whole = tokenizer(prompt, add_special_tokens=False).input_ids
            reconstructed = head_ids + tail_ids[index]
            if reconstructed != list(whole):
                raise SystemExit(f"{info['spec']['id']}: head + tail does not equal the whole prompt")
            if once is not None and list(once[index]) != list(whole):
                raise SystemExit(f"{info['spec']['id']}: basal tokens_once disagrees with the whole prompt")
            lines.append("\t".join([
                f"s{size}", info["spec"]["id"], info["spec"]["type"],
                basal_prompt.lang_of(state + info["spec"]["question"]),
                str(actual), f"{info['temperature']:.12f}", str(len(info["spec"]["options"])),
                csv(info["codes"]), csv(head_ids), csv(tail_ids[index]), csv(whole),
                escape(prompt),
            ]))
            item["prompts"].append(dict(filter=info["spec"]["id"], tokens=len(whole),
                                        tail_tokens=len(tail_ids[index]), codes=info["codes"],
                                        temperature=info["temperature"]))
        path = OUT_DIR / f"fixtures-s{size}.tsv"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        record["items"].append(item)
        print(f"{path.name}: {len(lines)} prompts, state {actual} tokens, "
              f"head {len(head_ids)} tokens, tails "
              f"{min(len(t) for t in tail_ids)}-{max(len(t) for t in tail_ids)} tokens, "
              f"whole {min(len(tokenizer(p, add_special_tokens=False).input_ids) for p in prompts)}-"
              f"{max(len(tokenizer(p, add_special_tokens=False).input_ids) for p in prompts)} tokens")

    (OUT_DIR / "fixtures.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {OUT_DIR / 'fixtures.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
