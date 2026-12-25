# AI Research Travel Agent

A learning repository exploring how an AI research assistant might prepare
documents for search and retrieval. The runnable artifact currently included is
an IBM Data Prep Kit PDF-to-Parquet demonstration, not a deployed research agent.

## What is implemented

The [notebook](Data_Prep_Kit_Demo%20%281%29.ipynb) demonstrates:

- Preparing sample PDF and ZIP inputs.
- Converting documents to Parquet records using Data Prep Kit's `Pdf2Parquet`
  transform and JSON content mode.
- Reading the generated Parquet tables with PyArrow and pandas.
- Inspecting the output directory and locating generated files.

The notebook records historical execution output. A fresh end-to-end run has
not been verified for the current environment.

## Reproducing the notebook

The saved notebook uses Python 3.11. Review the code before executing it; some
cells install dependencies and download sample files from the internet.

1. Open the notebook in an isolated Jupyter environment or Google Colab.
2. Review the setup cells. The transform example pins
   `data-prep-toolkit-transforms[pdf2parquet]==1.0.0a2`; it also uses pandas
   and PyArrow. A fresh environment is preferable to upgrading packages in an
   existing working environment.
3. Use non-sensitive sample documents for the input directory.
4. Run the transform cell with `tmp/input` and `tmp/output`.
5. Inspect the generated Parquet output. The example reads
   `archive1.parquet` and `redp5110-ch1.parquet`; use the actual output
   filenames if your inputs differ.

The example contains alternative setup commands from earlier experiments.
Use a single isolated environment rather than running every package-install
cell indiscriminately. The notebook requires internet access for its sample
downloads; it is not an offline deployment.

## Project direction

The research-assistant concept explores NLP, retrieval-augmented generation
(RAG), and IBM Granite. Semantic search, source-grounded summarization,
citation analysis, recommendations, and collaboration mapping are potential
next steps, not verified features of the code currently in this repository.

A useful next milestone is a small reproducible index of non-sensitive
documents, with retrieval tests and citations pointing to the source text.

## Historical screenshots

These screenshots are retained as project reference material rather than
evidence of a currently deployed or independently retested service.

<img width="936" height="931" alt="1" src="https://github.com/user-attachments/assets/30c4f51c-9dfc-4b85-a6c0-3ff737728ff5" />

<img width="820" height="765" alt="Screenshot 2025-08-03 115247" src="https://github.com/user-attachments/assets/777209ad-bff2-422d-9ae3-312afc839a7b" />

<img width="810" height="754" alt="Screenshot 2025-08-03 115619" src="https://github.com/user-attachments/assets/05f5fda9-79e7-49d2-b81f-9a7f9e1604c4" />

<img width="951" height="661" alt="Screenshot 2025-08-03 121206" src="https://github.com/user-attachments/assets/8431d69d-6f4a-46c0-aea7-1eb78ffeb6a3" />

## References

- [IBM Cloud](https://www.ibm.com/cloud)
- [IBM watsonx](https://www.ibm.com/products/watsonx)
- [IBM SkillsBuild](https://skillsbuild.org/)
- [Natural language processing](https://www.ibm.com/think/topics/natural-language-processing)
- [Retrieval-augmented generation](https://research.ibm.com/blog/retrieval-augmented-generation-RAG)

[Connect with me on LinkedIn](https://www.linkedin.com/in/hackwithas)

<img width="1024" height="1024" alt="ChatGPT Image Aug 4, 2025, 06_53_17 PM" src="https://github.com/user-attachments/assets/272e797e-766d-4814-8810-08ff18e05723" />
