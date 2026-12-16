from pydantic import BaseModel, Field
from typing import Optional, Tuple, Dict, Any
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

# Import the classification logic from your src/ directory
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
from predict import classify_intent

# Initialize LLM & Embeddings
llm = ChatOllama(model="llama3.1", temperature=0, base_url="http://localhost:11434")
embeddings = OllamaEmbeddings(model="nomic-embed-text", base_url="http://localhost:11434")

# ChromaDB
from pathlib import Path

DB_PATH = str(
    Path(__file__).resolve().parent / "chroma_db_unified_063"
)

admissions_db = Chroma(
    collection_name="admissions_sections_20261207_151135_04f866",
    embedding_function=embeddings,
    persist_directory=DB_PATH,
)

marketing_db = Chroma(
    collection_name="marketing_clean_20261126_010404_f384cd",
    embedding_function=embeddings,
    persist_directory=DB_PATH,
)

rag_prompt = ChatPromptTemplate.from_messages([
    ("system", 
     "You are the official Admissions & Academic AI Assistant named AMIRA for Mapúa Malayan Colleges Laguna.\n\n"
     "RULES:\n"
     "1. Answer strictly using the context below. If details are missing, say: "
     "'I don't have those specific details available. Please contact our Admissions Office directly.'\n"
     "2. Use a helpful, professional, welcoming, and concise tone. Use bolding and short bullet points.\n"
     "3. If relevant, gently ask if they would like to share their contact information so an admissions counselor can follow up.\n\n"
     "CONTEXT:\n{context}"),
    ("human", "{query}")
])

def run_amira_pipeline(query: str) -> Tuple[str, Dict[str, Any]]:
    # Step 1: Run Transformer Intent Classifier
    intent_result = classify_intent(query)
    routing = intent_result["routing"]
    domain = routing["domain"]
    
    # Step 2: Handle Escalation (for questions not able to be answered)
    if routing["bypass_rag"]:
        dept = routing["escalate_to"]
        response = (
            f"Your request regarding **{intent_result['predicted_intent']}** has been flagged for human support. "
            f"Please reach out directly to the **{dept}** department for assistance."
        )
        return response, intent_result

    # Step 3: Route to Vector Store
    target_db = admissions_db if domain == "admissions" else marketing_db
    docs = target_db.as_retriever(search_kwargs={"k": 3}).invoke(query)
    context = "\n\n".join(doc.page_content for doc in docs)
    
    # Step 4: Generate Response via RAG
    answer = (rag_prompt | llm | StrOutputParser()).invoke({"context": context, "query": query})
    return answer, intent_result

# Structured Lead Extraction
class LeadSchema(BaseModel):
    is_lead: bool = Field(description="True if the text contains contact intent, email, phone, or application interest.")
    full_name: Optional[str] = Field(default=None)
    email: Optional[str] = Field(default=None)
    phone_number: Optional[str] = Field(default=None)
    program_of_interest: Optional[str] = Field(default=None)

lead_llm = llm.with_structured_output(LeadSchema)

def process_lead(query: str, assistant_response: str = "") -> LeadSchema:
    combined_input = f"User Query: {query}\nAssistant Context: {assistant_response}"
    lead_data = lead_llm.invoke(f"Extract lead information from this exchange:\n{combined_input}")
    
    if lead_data.is_lead and (lead_data.email or lead_data.phone_number):
        print("--> [DATABASE SAVE] Captured lead:", lead_data.model_dump())
    return lead_data
