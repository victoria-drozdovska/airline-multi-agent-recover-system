# Create a simplified and more readable system architecture flowchart

diagram_code = """
flowchart TD
    %% Data Sources Layer - Top Row
    FS["📊 Flight Schedules"]
    CD["👥 Crew Data"] 
    WD["🌤️ Weather Data"]
    AS["✈️ Aircraft Status"]
    GD["🚪 Gates Data"]
    RD["📜 Regulatory DB"]
    
    %% Main Processing Flow
    ORC["🎯 ORCHESTRATOR AGENT<br/>Llama 3.2 11B<br/>Central Coordination"]
    
    DIA["📥 DATA INGESTION AGENT<br/>Llama 3.2 3B<br/>Data Parsing & Validation"]
    
    ETA["🔄 ETL AGENT<br/>Llama 3.2 7B<br/>Transform & Load Operations"]
    
    PRA["🔮 PREDICTOR AGENT<br/>Llama 3.2 7B<br/>Impact Analysis & Forecasting"]
    
    POA["📋 POLICY AGENT<br/>Llama 3.2 7B<br/>Regulatory Compliance"]
    
    OPA["⚡ OPTIMIZER AGENT<br/>Llama 3.2 11B<br/>Resource Optimization<br/>MILP/CP-SAT"]
    
    SIA["🧪 SIMULATOR AGENT<br/>Llama 3.2 7B<br/>Plan Testing & Validation"]
    
    EXA["💬 EXPLAINER AGENT<br/>Llama 3.2 7B<br/>Decision Explanation"]
    
    %% Database Layer - Bottom Row
    SDB["📦 STAGING<br/>DATABASE"]
    TDB["🔧 TRANSFORM<br/>DATABASE"] 
    PDB["🏭 PRODUCTION<br/>DATABASE"]
    
    %% Main Workflow with Large Sequence Numbers
    FS -.->|"① DATA"| DIA
    CD -.->|"① DATA"| DIA
    WD -.->|"① DATA"| DIA
    AS -.->|"① DATA"| DIA
    GD -.->|"① DATA"| DIA
    RD -.->|"① DATA"| DIA
    
    ORC ==>|"② COORDINATE"| DIA
    DIA ==>|"③ PARSED DATA"| ETA
    DIA ==>|"③ᵃ STORE"| SDB
    
    ETA ==>|"④ TRANSFORM"| TDB
    ETA ==>|"⑤ ANALYZE"| PRA
    
    PRA ==>|"⑥ᵃ PREDICTIONS"| POA
    PRA ==>|"⑥ᵇ FORECAST"| OPA
    
    POA ==>|"⑦ COMPLIANCE"| OPA
    OPA -.->|"⑧ RETRY LOOP<br/>IF VIOLATIONS"| POA
    
    OPA ==>|"⑨ SOLUTION"| SIA
    SIA ==>|"⑩ VALIDATION"| EXA
    
    EXA ==>|"⑪ DEPLOY"| PDB
    SIA ==>|"⑪ᵃ RESULTS"| PDB
    
    %% Orchestrator Coordination
    ORC -.->|"COORDINATE"| PRA
    ORC -.->|"COORDINATE"| POA
    ORC -.->|"COORDINATE"| OPA
    ORC -.->|"COORDINATE"| SIA
    
    %% Positioning for clean layout
    FS ~~~ CD ~~~ WD ~~~ AS ~~~ GD ~~~ RD
    SDB ~~~ TDB ~~~ PDB
    
    %% Enhanced styling for maximum readability
    classDef dataSource fill:#B3E5EC,stroke:#1FB8CD,stroke-width:3px
    classDef agent fill:#FFCDD2,stroke:#DB4545,stroke-width:3px
    classDef database fill:#A5D6A7,stroke:#2E8B57,stroke-width:3px
    classDef orchestrator fill:#FFEB8A,stroke:#D2BA4C,stroke-width:4px
    
    class FS,CD,WD,AS,GD,RD dataSource
    class DIA,ETA,PRA,POA,OPA,SIA,EXA agent
    class ORC orchestrator
    class SDB,TDB,PDB database
"""

# Create the final optimized diagram with maximum readability
png_path, svg_path = create_mermaid_diagram(
    diagram_code, 
    png_filepath='system_architecture_final.png',
    svg_filepath='system_architecture_final.svg',
    width=2000,
    height=1400
)

print(f"Final optimized system architecture flowchart saved as:")
print(f"PNG: {png_path}")
print(f"SVG: {svg_path}")