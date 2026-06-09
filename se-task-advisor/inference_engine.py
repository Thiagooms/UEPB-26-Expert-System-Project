import json
from pathlib import Path


DEFAULT_RULES_PATH = Path(__file__).with_name("rules.json")


def load_rules(path=DEFAULT_RULES_PATH):
    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)
    return data["rules"]


def condition_matches(actual, expected):
    if isinstance(expected, list):
        return actual in expected

    if isinstance(expected, dict):
        if "in" in expected:
            return actual in expected["in"]
        if "not" in expected:
            return actual != expected["not"]

    return actual == expected


def rule_matches(rule, facts):
    for key, expected in rule.get("conditions", {}).items():
        if not condition_matches(facts.get(key), expected):
            return False
    return True


def risk_level(score):
    if score >= 8:
        return "alto"
    if score >= 4:
        return "medio"
    return "baixo"


def dedupe(items):
    seen = set()
    result = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def build_diagnosis(facts, fired_rules, score):
    level = risk_level(score)

    if not fired_rules:
        return (
            "Diagnostico: nao houve regras suficientes para classificar a task com seguranca. "
            "O workflow recomendado e revisar as respostas, levantar mais contexto do projeto e "
            "so entao pedir apoio da IA."
        )

    recommendations = []
    factors = []
    for rule in fired_rules:
        factors.append(rule["name"].lower())
        recommendations.extend(rule.get("recommendations", []))

    recommendations = dedupe(recommendations)
    factors = dedupe(factors)

    if level == "alto":
        opening = (
            "Diagnostico: esta task apresenta risco alto para uso direto da IA. "
            "O sistema recomenda tratar a atividade como uma mudanca que precisa de planejamento, "
            "validacao tecnica e revisao humana antes do merge."
        )
    elif level == "medio":
        opening = (
            "Diagnostico: esta task apresenta risco medio. "
            "A IA pode ajudar, mas o workflow deve preservar contexto, criterios de aceite e validacao "
            "antes da implementacao ser considerada pronta."
        )
    else:
        opening = (
            "Diagnostico: esta task apresenta risco baixo. "
            "O uso da IA pode ser mais direto, desde que o desenvolvedor ainda revise a saida e valide "
            "o resultado antes de abrir o PR."
        )

    reason_text = "Fatores identificados: " + "; ".join(factors) + "."
    workflow_text = " ".join(recommendations)

    return f"{opening} {reason_text} Workflow recomendado: {workflow_text}"


def infer(facts, rules_path=DEFAULT_RULES_PATH):
    rules = load_rules(rules_path)
    fired_rules = [rule for rule in rules if rule_matches(rule, facts)]
    score = sum(int(rule.get("weight", 0)) for rule in fired_rules)

    return {
        "facts": facts,
        "score": score,
        "risk_level": risk_level(score),
        "fired_rules": fired_rules,
        "diagnosis": build_diagnosis(facts, fired_rules, score),
    }
