 #!/bin/bash
  # RedLine Demo Commands - CORRECTED SYNTAX

  cd /Users/abhinavgurkar/RedLine
  source .venv/bin/activate

  # ========================================
  # 1. BASIC EVAL RUN (Works!)
  # ========================================
  agentbench run --suite baseline


  # ========================================
  # 2. BEHAVIORAL DIFF
  # ========================================
  # Requires: Both versions have completed eval runs
  agentbench diff \
    96983ab8-7410-44ee-9247-9a1104d6e8f4 \
    c1f6b605-605b-4389-b677-280744424cd3


  # ========================================
  # 3. LOAD TEST
  # ========================================
  agentbench load \
    c1f6b605-605b-4389-b677-280744424cd3 \
    --message "How many days do I have to return an item?" \
    --users 50 \
    --duration 30


  # ========================================
  # 4. CI CHECK (GitHub Actions only - for demo, show YAML)
  # ========================================
  # Don't run locally! Show this in GitHub Actions workflow instead
  # agentbench ci-check --agent rag-agent --suite baseline


  # ========================================
  # 5. OTHER USEFUL COMMANDS
  # ========================================

  # List all commands
  agentbench --help

  # Get help for specific command
  agentbench run --help
  agentbench diff --help
  agentbench load --help

  ---