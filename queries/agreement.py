"""Compare human labels with Claude's labels and with the numeric threshold rule.
Fill the human_label column in docs/label_sample.csv first (CONSISTENT / INCONSISTENT / UNCLEAR)."""
import pandas as pd
h = pd.read_csv("docs/label_sample.csv", dtype=str)
a = pd.read_csv("docs/ai_labels.csv", dtype=str)
df = h.merge(a, on=["code", "claim_type"])
df = df[df["human_label"].notna() & (df["human_label"].str.strip() != "")]
df["human_label"] = df["human_label"].str.strip().str.upper()
n = len(df)
ai = (df["human_label"] == df["ai_label"]).sum()
rule = (df["human_label"] == df["rule_flag"]).sum()
out = [f"Products hand-labelled: {n}",
       f"Claude vs human agreement: {ai}/{n} = {100*ai/n:.0f}%",
       f"Threshold rule vs human agreement: {rule}/{n} = {100*rule/n:.0f}%", "",
       "Claude vs human (rows = human, columns = Claude):",
       pd.crosstab(df["human_label"], df["ai_label"]).to_string(), "",
       "Disagreements with Claude:"]
for _, r in df[df["human_label"] != df["ai_label"]].iterrows():
    out.append(f"  {r['product_name']}: human={r['human_label']}, Claude={r['ai_label']} ({r['ai_reason']})")
text = "\n".join(out); print(text); open("docs/agreement.txt", "w").write(text)
