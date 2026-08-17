---                                                                                                                                  
  What this is                                                                                                                         
                                                                                                                                       
  A three-pass AI pipeline that turns a daily RSS crawl into reviewed, ready-to-post social copy — routed by topic, scored for         
  relevance, and written in six distinct executive voices.                                                                             
                                                                                                                                       
  Built for a Web3 security company's content team. Runs once a day. Costs about $0.25.                                                
                                                            
  ---                                                                                                                                  
  What it does                                              
                                                                                                                                       
  Fetches articles from 30+ configured RSS sources across crypto news, institutional finance, and regulatory publications — including
  paywalled outlets like Bloomberg, WSJ, the Financial Times, the Economist, and the New York Times, where it works from headlines and 
  previews.                                                 
                                                                                                                                       
  Classifies each article with Claude: relevance score 1-5, narrative mapping (risk infrastructure, programmable compliance, continuous
   assurance, etc.), stakeholder assignment, and a verification flag. Articles from unverified or social sources are flagged and     
  handled separately.                                                                                                                  
                                                            
  Generates copy for articles scoring 4-5: LinkedIn and X posts in six distinct voices — company, CEO, CRO, VP Americas, VP EMEA, VP   
  APAC — each with a corpus-derived voice profile, generation rules, and few-shot exemplars drawn from real call transcripts.
                                                                                                                                       
  Runs guardrails on every post before it leaves the system: competitor mentions, unverified claims, speculation, fearmongering,       
  self-promotion overreach, regulatory claims, AI writing patterns.                                                                  
                                                                                                                                       
  Delivers a structured Slack digest. Each article gets a parent message (score, narrative, suggested owner, why it matters) with copy 
  as threaded replies, one per voice and platform, each marked pass or fail with suggested revisions where needed.                   
                                                                                                                                       
  Approval loop: react ✅ to any copy block in Slack and it's automatically appended to the right tab in a shared Google Doc, headed   
  with the article title, source, and date.                                                                                          
                                                                                                                                       
  ---                                                       
  Architecture                                                                                                                       

  main.py           Entry point and env validation
  pipeline.py       Orchestration: fetch → classify → generate → guardrail
  prompts.py        All prompt templates: classifier, copy writer, guardrail checker                                                   
  sources.py        RSS feed config, priority entities, competitor list
  slack_digest.py   Slack message formatting and delivery                                                                              
  listener.py       FastAPI webhook: Slack reaction events → Google Docs                                                               
  google_docs.py    Append approved copy to the correct tab                                                                          
                                                                                                                                       
  Three Claude calls per qualifying article. One webhook server for the approval loop. No database — state lives in a .last_run        
  timestamp file and the Google Doc.        
