"""Transparent, a-priori Big-Five-inspired rubrics.

The weights are hand-specified from the psycholinguistic literature and should
be read as an *exploratory operationalisation*, not as a validated personality
test.  Every component names a feature, a weight, and whether the feature is
expected to load positively (+1) or negatively (-1) on the dimension.
"""

from __future__ import annotations

from dataclasses import dataclass

from .features import FEATURE_BY_KEY


@dataclass(frozen=True)
class RubricComponent:
    feature: str
    weight: float  # absolute weight; weights within a dimension sum to 1.0
    direction: int  # +1 or -1
    zh_rationale: str
    en_rationale: str


@dataclass(frozen=True)
class Dimension:
    key: str
    zh_name: str
    en_name: str
    zh_description: str
    en_description: str
    components: tuple[RubricComponent, ...]
    zh_high_note: str
    en_high_note: str

    def raw_score(self, feature_z: dict[str, float]) -> float:
        return sum(
            component.weight * component.direction * feature_z[component.feature]
            for component in self.components
        )


DIMENSIONS: tuple[Dimension, ...] = (
    Dimension(
        key="openness",
        zh_name="开放性",
        en_name="Openness",
        zh_description=(
            "对经验、观念与审美刺激的接纳程度。本量尺由认知词、词汇多样性、"
            "感官与自然意象词以及问号率构成。"
        ),
        en_description=(
            "Receptivity to experience, ideas and aesthetic stimuli. The scale "
            "combines cognitive words, lexical diversity, sensory/nature words and "
            "question-mark rate."
        ),
        components=(
            RubricComponent(
                "cognitive",
                0.35,
                1,
                "认知加工词汇与经验开放性、抽象思考相关（Pennebaker & King, 1999；Tausczik & Pennebaker, 2010）。",
                "Cognitive-processing words are associated with openness and abstract thought (Pennebaker & King, 1999; Tausczik & Pennebaker, 2010).",
            ),
            RubricComponent(
                "mattr",
                0.30,
                1,
                "词汇多样性是认知复杂性最常用的文本指标之一（Schwartz et al., 2013）。",
                "Lexical diversity is a common textual marker of cognitive complexity (Schwartz et al., 2013).",
            ),
            RubricComponent(
                "sensory",
                0.20,
                1,
                "感官与自然意象词被作为审美感知和体验寻求的探索性线索。",
                "Sensory and nature imagery is used here as an exploratory marker of aesthetic engagement and experience seeking.",
            ),
            RubricComponent(
                "question_rate",
                0.15,
                1,
                "疑问语气提示探究与好奇；该指标为探索性。",
                "Question marks are treated as an exploratory marker of inquiry and curiosity.",
            ),
        ),
        zh_high_note=(
            "在本量尺中，开放性把认知加工、词汇多样性、感官体验与疑问语气放在同一轴上。"
            "高分可能对应一种以观察、追问和审美体验组织经验的书写姿态；"
            "但同样的特征也可能来自回忆、自然或抒情主题。"
        ),
        en_high_note=(
            "This scale places cognitive processing, lexical diversity, sensory experience "
            "and interrogative tone on one axis. A high score may accompany a writing stance "
            "organised around observation, inquiry and aesthetic experience; the same features "
            "can also follow from memoir, nature or lyrical themes."
        ),
    ),
    Dimension(
        key="conscientiousness",
        zh_name="尽责性",
        en_name="Conscientiousness",
        zh_description=(
            "目标导向、计划性与自我约束。该量尺是探索性操作化："
            "成就/工作词和确定性词为正指标，否定词和句长波动为反指标。"
            "其预测效度在本项目中未经验证。"
        ),
        en_description=(
            "Goal orientation, planfulness and self-regulation. This is an "
            "exploratory operationalisation: achievement/work words and certainty "
            "words load positively, whereas negation and sentence-length variability "
            "load negatively. Its predictive validity is not established here."
        ),
        components=(
            RubricComponent(
                "achievement",
                0.35,
                1,
                "成就与工作词汇通常与目标导向、尽责倾向相关（Schwartz et al., 2013）。",
                "Achievement and work words are commonly associated with goal orientation and conscientiousness (Schwartz et al., 2013).",
            ),
            RubricComponent(
                "certainty",
                0.25,
                1,
                "确定性词汇被作为判断坚定性与表达结构感的弱指标。",
                "Certainty words are used as a weak marker of decisiveness and structural firmness.",
            ),
            RubricComponent(
                "negation",
                0.20,
                -1,
                "依据既有词汇研究发现，否定词在此作为反向指标（Pennebaker & King, 1999；Park et al., 2015）。",
                "Following prior lexicon findings, negation is treated as a negative indicator (Pennebaker & King, 1999; Park et al., 2015).",
            ),
            RubricComponent(
                "sentence_len_cv",
                0.20,
                -1,
                "句长波动较小被作为表达组织性与稳定性的弱指标；该假设为探索性。",
                "Low sentence-length variability is used as a weak exploratory marker of organised, steady expression.",
            ),
        ),
        zh_high_note=(
            "在本量尺中，尽责性以成就与工作词、确定性词为主要正向线索，并把否定词与"
            "句长波动作为反向线索。高分可能呈现一种目标清晰、表达有序的书写风格；"
            "但后两条线索较弱，也可能受文体与对话情境影响。"
        ),
        en_high_note=(
            "This scale treats achievement/work words and certainty language as its main "
            "positive cues and negation and sentence-length variability as reverse cues. "
            "A high score may suggest a goal-directed, orderly style; the latter cues are "
            "weak and may reflect genre or dialogue context."
        ),
    ),
    Dimension(
        key="extraversion",
        zh_name="外向性",
        en_name="Extraversion",
        zh_description=(
            "社交参与、积极情感与表达能量。本量尺由积极情绪词、社交词、"
            "第一人称复数、感叹号率和较短句长构成。"
        ),
        en_description=(
            "Social engagement, positive affect and expressive energy. The scale "
            "combines positive-emotion words, social words, first-person plural "
            "pronouns, exclamation marks and shorter sentences."
        ),
        components=(
            RubricComponent(
                "positive_emotion",
                0.30,
                1,
                "积极情绪词与外向性、社交取向的文本线索一致（Pennebaker & King, 1999；Tausczik & Pennebaker, 2010）。",
                "Positive-emotion words align with extraversion and social orientation in text (Pennebaker & King, 1999; Tausczik & Pennebaker, 2010).",
            ),
            RubricComponent(
                "social",
                0.25,
                1,
                "社交与关系词汇反映他人取向与社会参与（Tausczik & Pennebaker, 2010）。",
                "Social and relational words reflect other-orientation and social engagement (Tausczik & Pennebaker, 2010).",
            ),
            RubricComponent(
                "pronoun_we",
                0.15,
                1,
                "第一人称复数指称体现包容性和群体归属。",
                "First-person plural pronouns indicate inclusiveness and group belonging.",
            ),
            RubricComponent(
                "exclamation_rate",
                0.15,
                1,
                "感叹号被作为情感表达强度和表达能量的弱指标。",
                "Exclamation marks are treated as a weak marker of emotional intensity and expressive energy.",
            ),
            RubricComponent(
                "sentence_len_mean",
                0.15,
                -1,
                "较短的句子被作为高能量、对话性的弱线索；该假设为探索性。",
                "Shorter sentences are treated as an exploratory marker of high energy and conversationality.",
            ),
        ),
        zh_high_note=(
            "在本量尺中，外向性把积极情绪、社交与关系词、第一人称复数、感叹号和较短句子"
            "放在同一轴上。高分可能构成一种向他人开放、情感外显的叙述声音；这些特征也会"
            "随书信、对话或抒情文体而变化。"
        ),
        en_high_note=(
            "This scale places positive emotion, social and relational words, first-person "
            "plurals, exclamation marks and shorter sentences on one axis. A high score may "
            "form an outward-facing, emotionally expressive voice; these features also vary "
            "by letters, dialogue and lyrical genres."
        ),
    ),
    Dimension(
        key="agreeableness",
        zh_name="宜人性",
        en_name="Agreeableness",
        zh_description=(
            "合作、信任、亲近与低敌意。本量尺由积极情绪词、社交词、"
            "第一人称复数以及较低的否定词和愤怒词频率构成。"
        ),
        en_description=(
            "Cooperation, trust, warmth and low hostility. The scale combines "
            "positive-emotion words, social words and first-person plural pronouns "
            "with lower rates of negation and anger words."
        ),
        components=(
            RubricComponent(
                "positive_emotion",
                0.30,
                1,
                "积极情绪词与亲和、合作性的文本语气相关。",
                "Positive-emotion words are associated with warm, cooperative textual tone.",
            ),
            RubricComponent(
                "social",
                0.20,
                1,
                "社交与关系词汇反映亲近和关系投入。",
                "Social and relational words reflect warmth and relational investment.",
            ),
            RubricComponent(
                "pronoun_we",
                0.15,
                1,
                "第一人称复数体现包容与归属。",
                "First-person plural pronouns signal inclusiveness and belonging.",
            ),
            RubricComponent(
                "negation",
                0.20,
                -1,
                "否定词频率在此作为对抗性或分歧语气的反向指标；属于探索性操作化。",
                "Negation frequency is treated as a reverse marker of adversarial or divergent tone; this is exploratory.",
            ),
            RubricComponent(
                "anger",
                0.15,
                -1,
                "愤怒词与敌意和低宜人性的语言线索相关。",
                "Anger words are associated with hostility and lower agreeableness cues.",
            ),
        ),
        zh_high_note=(
            "在本量尺中，宜人性以积极情绪、社交词和包容性人称作为正向线索，并把较少的"
            "否定词与愤怒词作为反向线索。高分可能形成一种温和、亲近的叙述语气；"
            "这也可能来自抒情散文的文体惯例。"
        ),
        en_high_note=(
            "This scale treats positive emotion, social words and inclusive pronouns as "
            "positive cues and lower negation and anger as reverse cues. A high score may "
            "produce a warm, affiliative voice; lyrical essay conventions can also produce "
            "this pattern."
        ),
    ),
    Dimension(
        key="emotional_sensitivity",
        zh_name="情绪敏感性",
        en_name="Emotional Sensitivity",
        zh_description=(
            "对应大五人格中的神经质（Neuroticism）维度，此处采用较中性的标签。"
            "本量尺由消极情绪词、焦虑词、第一人称单数和推测/犹豫词构成，"
            "捕捉文本中的消极情感、自我关注与不确定感。"
        ),
        en_description=(
            "The Big Five Neuroticism dimension, relabelled in more neutral terms. "
            "The scale combines negative-emotion words, anxiety words, first-person "
            "singular pronouns and tentative words, capturing negative affect, "
            "self-focus and uncertainty in text."
        ),
        components=(
            RubricComponent(
                "negative_emotion",
                0.35,
                1,
                "消极情绪词频率与消极情感倾向相关（Pennebaker & King, 1999；Schwartz et al., 2013）。",
                "Negative-emotion word frequency is associated with negative affectivity (Pennebaker & King, 1999; Schwartz et al., 2013).",
            ),
            RubricComponent(
                "anxiety",
                0.25,
                1,
                "焦虑词直接对应情绪敏感性。",
                "Anxiety words directly index emotional sensitivity.",
            ),
            RubricComponent(
                "pronoun_i",
                0.25,
                1,
                "第一人称单数专注自我，与自我关注和情绪敏感性相关（Tausczik & Pennebaker, 2010）。",
                "First-person singular pronouns index self-focus and are associated with emotional sensitivity (Tausczik & Pennebaker, 2010).",
            ),
            RubricComponent(
                "tentative",
                0.15,
                1,
                "推测与犹豫词反映不确定感和反复思虑的弱线索。",
                "Tentative words are a weak marker of uncertainty and rumination.",
            ),
        ),
        zh_high_note=(
            "在本量尺中，情绪敏感性把消极情绪、焦虑、第一人称单数和推测/犹豫词放在同一"
            "轴上。高分可能呈现一种内省、忧虑或自我关注的叙述；这并不等同于临床意义上的"
            "神经质，也可能由疾病、离别或自传性主题引发。"
        ),
        en_high_note=(
            "This scale places negative affect, anxiety, first-person singular pronouns and "
            "tentative words on one axis. A high score may produce an inward, worried or "
            "self-focused voice; this is not equivalent to clinical neuroticism and can be "
            "prompted by illness, loss or autobiographical themes."
        ),
    ),
)

DIMENSION_BY_KEY: dict[str, Dimension] = {dim.key: dim for dim in DIMENSIONS}
DIMENSION_KEYS: tuple[str, ...] = tuple(dim.key for dim in DIMENSIONS)


def validate_rubrics() -> None:
    keys = [dim.key for dim in DIMENSIONS]
    if len(keys) != len(set(keys)):
        raise RuntimeError("duplicate dimension keys")
    for dimension in DIMENSIONS:
        total = sum(component.weight for component in dimension.components)
        if abs(total - 1.0) > 1e-9:
            raise RuntimeError(f"{dimension.key}: component weights sum to {total}, not 1.0")
        for component in dimension.components:
            if component.feature not in FEATURE_BY_KEY:
                raise RuntimeError(f"{dimension.key}: unknown feature {component.feature}")
            if component.direction not in (-1, 1):
                raise RuntimeError(f"{dimension.key}: invalid direction {component.direction}")
            if not 0 < component.weight < 1:
                raise RuntimeError(f"{dimension.key}: invalid weight {component.weight}")


validate_rubrics()
