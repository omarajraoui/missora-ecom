#!/usr/bin/env python3
"""Compile reviewed FR/EN fixtures without a model or application submission.

This checks the document pipeline, not the writing quality of a live model.
Run from the project root: .venv/bin/python verify_documents.py
"""
import json
from pathlib import Path

from src.compiler import compile_cv, compile_letter
from src.document_quality import select_bullets, assess_draft, assess_pdf
from src.profile_language import localize_truth

ROOT = Path(__file__).resolve().parent


def main():
    truth = json.loads((ROOT / 'data/truth.json').read_text())
    truth['profile']['addresses'] = {}
    truth['profile']['locations'] = {}
    output = ROOT / 'output' / 'document_verification_20261027'
    variants = [
        ('java_fr', 'fr', 'Développeur freelance Java Spring Boot / React', 'Java Spring Boot React API REST Docker PostgreSQL'),
        ('ai_fr', 'fr', 'Développeur freelance Python / IA', 'Python RAG LLM agents IA n8n JSON'),
        ('devops_fr', 'fr', 'Ingénieur logiciel / DevOps freelance', 'OpenShift Kubernetes GitLab Terraform Ansible Prometheus Grafana'),
        ('fullstack_en', 'en', 'Freelance Software Engineer', 'We are looking for a developer with Java and Python in our team, working with React and Docker.'),
    ]
    counts = {'freelance': 3, 'atos': 4, 'adria': 2, 'sqli': 1, 'mobiblanc': 1}
    reports = []
    for key, language, title, description in variants:
        localized = localize_truth(truth, language)
        offer = {'title': title, 'description': description, 'company': 'Example client (test fixture)', 'language': language}
        selected = [{'id': e['id'], 'bullets': select_bullets(e, offer, counts[e['id']])} for e in localized['experiences']]
        if language == 'fr':
            body = (
                "Diplômé d'un Master 2 MIAGE à Paris Dauphine-PSL et d'un diplôme d'ingénieur de l'ENSIAS, "
                "je vous propose mon intervention en freelance pour vos projets logiciels. Mon parcours associe "
                "le développement backend et frontend, la mise en production et l'intégration d'IA. Les réalisations "
                "ci-dessous permettent de situer concrètement cette expérience.\n\n"
                "Chez Atos, dans le cadre des Jeux Olympiques de Paris 2024, j'ai développé des applications "
                "de monitoring en React avec intégration GraphQL, puis contribué aux déploiements sur OpenShift "
                "et Kubernetes. Mon activité indépendante m'a ensuite permis de mener une migration vers des "
                "microservices Java Spring Boot, de développer un chatbot avec indexation documentaire et de "
                "mettre en place des pipelines CI/CD GitLab. J'ai également conçu des workflows de prospection "
                "orientés n8n et exploré des architectures RAG en Python.\n\n"
                "Disponible immédiatement, je serais ravi d'échanger sur votre besoin, le périmètre technique, "
                "les livrables et les modalités de collaboration. Cet échange permettrait d'identifier les "
                "réalisations les plus proches de vos priorités et de préciser les éventuels sujets nécessitant "
                "une montée en compétence avant de convenir d'une intervention."
            )
        else:
            body = (
                "With a Master’s degree in MIAGE from Paris Dauphine-PSL and an engineering degree from ENSIAS, "
                "I would like to discuss a freelance software development assignment with your team. My experience "
                "combines backend and frontend development, production deployment and AI integration. The following "
                "examples provide concrete evidence of this work.\n\n"
                "At Atos, I developed React monitoring applications with GraphQL integration for the Paris 2024 "
                "Olympic Games and contributed to deployments on OpenShift and Kubernetes. During my subsequent "
                "independent work, I migrated an e-commerce platform to Java Spring Boot microservices, developed "
                "an AI chatbot using document indexing, and implemented GitLab CI/CD pipelines. I also designed "
                "n8n prospecting workflows and explored RAG architectures in Python. These projects involved "
                "both implementing software and preparing it for use in operational environments.\n\n"
                "I am available immediately and would welcome a conversation about your technical priorities, "
                "expected deliverables and working arrangements. We can identify which parts of my experience "
                "best address your needs and clarify any areas that would require additional preparation. "
                "This would help us agree on a practical scope for an independent collaboration."
            )
        analysis = {'track': 'tech', 'language': language, 'title_suggestion': title,
                    'company_name': offer['company'], 'offer_location': 'Paris',
                    'adapted_summary': localized['summaries']['tech']}
        draft = {'analysis': analysis, 'adapted_bullets': {'experiences': selected},
                 'letter': {'company_name': offer['company'], 'position': title, 'body': body}}
        report = {'fixture': key, 'model_called': False, 'content': assess_draft(draft, localized)}
        destination = str(output / key)
        cv = compile_cv(truth, analysis, draft['adapted_bullets'], destination)
        letter = compile_letter(draft['letter'], truth, destination, analysis)
        report.update(cv={**assess_pdf(cv, 'cv'), 'path': cv}, letter={**assess_pdf(letter, 'letter'), 'path': letter})
        for path in (cv, letter):
            tex = Path(path).with_suffix('.tex').read_text()
            if '<<' in tex or '>>' in tex:
                raise RuntimeError('Placeholder non résolu dans ' + path)
        expected_date = 'June 2026' if language == 'en' else 'Juin 2026'
        cv_source = Path(cv).with_suffix('.tex').read_text()
        if expected_date not in cv_source:
            raise RuntimeError('Date freelance absente du CV')
        if language == 'en':
            letter_source = Path(letter).with_suffix('.tex').read_text()
            if 'Professional Experience' not in cv_source or 'Yours sincerely,' not in letter_source:
                raise RuntimeError('Localisation anglaise incomplète')
        (output / key / 'summary.json').write_text(json.dumps(draft, ensure_ascii=False, indent=2))
        reports.append(report)
    (output / 'report.json').write_text(json.dumps(reports, ensure_ascii=False, indent=2))
    print(json.dumps(reports, ensure_ascii=False, indent=2))
    return int(any(report[kind]['issues'] for report in reports for kind in ('cv', 'letter')))


if __name__ == '__main__':
    raise SystemExit(main())
