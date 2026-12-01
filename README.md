# P4Ms: Privacy Measurements for Multistage and Multimodal Models

**TL;DR:** P4Ms is a benchmark dataset that places synthetic personal data into every training stage and
modality of a large multimodal model. Auditing 158 models shows that the final multimodal adaptation stage and
the vision and speech modalities leak the most, that greedy decoding extracts up to 42.0% of the personal data,
and that none of the tested defenses lowers leakage without a cost in utility, data or compute.

**Abstract:** Large Multimodal Models (LMMs) are commonly trained in several distinct stages, integrating data
from diverse modalities. While privacy risks are well studied for unimodal, pre-trained Large Language Models
(LLMs), there is a lack of similar analyses for the complex multistage, multimodal training pipelines of modern
LMMs. To bridge this gap, we introduce Privacy Measurements for Multistage and Multimodal Models (P4Ms), a
benchmark dataset with synthetic PII spanning five training stages and three modalities. We adapt a
state-of-the-art membership inference attack and propose a framework for measuring privacy risk across the
training pipeline. With this framework, we perform the first empirical privacy audit across training stages and
modalities on 158 LMMs trained with P4Ms. We find that privacy risks vary across these dimensions, with the final
multimodal adaptation and the vision and speech modalities contributing most to overall leakage. In the
cross-modal setup, we find asymmetric leakage, with visual queries exposing speech training data more than the
reverse. We then measure whether LMMs can recall and expose PII from training data using greedy extraction. We
extract up to 42.0% of PII, with the success increasing sharply once training crosses a threshold. To mitigate
these risks, we evaluate both data-level and model-level defenses on the most vulnerable models. Scrubbing can
increase observed membership-inference leakage among surviving PII. Model-level defenses provide modest
protection at varying utility costs.