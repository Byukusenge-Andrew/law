#!/usr/bin/env python3
"""
mcp_server.py - Model Context Protocol (MCP) Server for Rights Navigator.
Exposes standard stdio-based JSON-RPC tools, letting LLM agents lookup laws
and index new PDF/text guidelines dynamically.
"""

import os
import json
import sqlite3
from rag_engine import BM25Retriever

# Try importing FastMCP from standard mcp SDK
try:
    from mcp.server.fastmcp import FastMCP
    FastMCP_AVAILABLE = True
except ImportError:
    FastMCP_AVAILABLE = False


if not FastMCP_AVAILABLE:
    # Fallback to output a descriptive error if user launches without packages
    import sys
    print("Error: The 'mcp' Python SDK is not installed.", file=sys.stderr)
    print("Please run: pip install mcp", file=sys.stderr)
    sys.exit(1)


# Initialize FastMCP Server
mcp = FastMCP("RightsNavigator")
retriever = BM25Retriever()


@mcp.tool()
def query_legislation(query: str, country: str = "All", language: str = "All", limit: int = 3) -> str:
    """
    Search the local legal database for a query.
    Useful for looking up contract clauses, labor acts, minimum wage policies, 
    corporate compliance rules, acquisitions, and mergers.
    
    Args:
        query: The search term or question.
        country: Target country code (e.g. 'Kenya', 'Nigeria', 'Rwanda') or 'All'.
        language: BCP-47 language filter (e.g. 'en', 'sw', 'fr') or 'All'.
        limit: Max number of context passages to retrieve.
    """
    try:
        hits = retriever.retrieve(
            query, 
            top_k=limit, 
            mode="hybrid", 
            country_filter=country, 
            language_filter=language
        )
        if not hits:
            return f"No matching legal passages found in scope [Country: {country}, Language: {language}]."
        
        output = []
        for i, hit in enumerate(hits):
            output.append(
                f"[{i+1}] Source: {hit['source']} | Score: {hit['score']}\n"
                f"Content: {hit['content']}\n"
                + "-"*50
            )
        return "\n".join(output)
    except Exception as e:
        return f"Error executing database lookup: {str(e)}"


@mcp.tool()
def list_available_jurisdictions() -> str:
    """
    Inspect what legal jurisdictions (countries) and language files are currently indexed and available.
    """
    db_path = "data/legal_kb.db"
    if not os.path.exists(db_path):
        return "No local database exists. Ingest documents first."
    
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT country FROM chunks WHERE country IS NOT NULL")
            countries = [row[0] for row in cursor.fetchall()]
            
            cursor.execute("SELECT DISTINCT language FROM chunks WHERE language IS NOT NULL")
            languages = [row[0] for row in cursor.fetchall()]
        
        return json.dumps({
            "available_countries": countries,
            "available_languages": languages
        }, indent=2)
    except Exception as e:
        return f"Error querying SQLite database: {str(e)}"


@mcp.tool()
def index_new_document(filepath: str, country: str, language: str) -> str:
    """
    Index a new PDF or text file on disk into the SQLite legal knowledge base,
    making its text immediately available for retrieval.
    
    Args:
        filepath: Absolute or relative file path on disk (must end in .txt, .md, or .pdf).
        country: Country/region code to tag the document with.
        language: BCP-47 language code of the document (e.g. 'en', 'sw', 'fr').
    """
    if not os.path.exists(filepath):
        return f"Error: Local file '{filepath}' does not exist."
    
    try:
        retriever.index_document(filepath, country=country, language=language)
        return f"Success: Parsed and indexed '{os.path.basename(filepath)}' for [Country: {country}, Language: {language}]."
    except Exception as e:
        return f"Error processing file: {str(e)}"


if __name__ == "__main__":
    # Runs the stdio JSON-RPC transport server
    mcp.run()
