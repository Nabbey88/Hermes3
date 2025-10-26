import os
import re
import json
from colorama import Fore, Style
import google.generativeai as genai

class Web3AgentHandler:
    def __init__(self, web3_handler):
        """Initialize the Web3 Agent Handler"""
        self.web3_handler = web3_handler
        self.google_api_key = os.getenv('GOOGLE_API_KEY')
        
        # Initialize Google AI if API key is available
        if self.google_api_key:
            genai.configure(api_key=self.google_api_key)
        else:
            print(Fore.RED + "Warning: GOOGLE_API_KEY not found in environment variables")

    def start_chat(self, prompt: str = None) -> None:
        """Start an interactive chat session with the Web3 AI agent"""
        try:
            if not self.google_api_key:
                print(Fore.RED + "Error: GOOGLE_API_KEY not found in environment variables. Check your .env file.")
                return
                
            try:
                # Configure Gemini model
                model = genai.GenerativeModel('gemini-2.5-flash')
                chat = model.start_chat(history=[])
                
                # Initialize with system prompt
                system_prompt = self._initialize_agent_knowledge()
                try:
                    response = chat.send_message(system_prompt)
                    print(Fore.CYAN + "\nH3 Agent Chat Interface")
                    print("═" * 50)
                    print(Style.RESET_ALL + "Type 'exit' to end the chat")
                    print("═" * 50 + "\n")
                    print(Fore.BLUE + "H3: Hello! I'm H3, your Web3 assistant. How can I help you today?" + Style.RESET_ALL)
                except Exception as e:
                    if "503" in str(e):
                        print(Fore.RED + "\nGoogle API service temporarily unavailable.")
                        print("Please try again in a few minutes." + Style.RESET_ALL)
                    else:
                        print(Fore.RED + f"\nError initializing chat: {str(e)}")
                    return
                
                # Interactive chat loop
                while True:
                    user_input = input(Fore.GREEN + "You: " + Style.RESET_ALL)
                    print()  # Add newline after user input
                    
                    if user_input.lower() in ['exit', 'quit', 'q']:
                        print(Fore.CYAN + "\nEnding chat session...")
                        break
                        
                    if not user_input.strip():
                        continue

                    try:
                        # First check if this is a confirmation
                        if user_input.lower() in ['yes', 'y', 'confirm', 'ok', 'sure', 'execute', 'go', 'do it', 'yh', 'yep', 'yup', 'yeah']:
                            if hasattr(self, '_last_prepared_command'):
                                command = self._last_prepared_command
                                
                                # Handle TA commands differently
                                if 'ta' in command:
                                    ta_command = ' '.join(command.split()[2:])  # Skip both '/0x' and 'ta'
                                    self.web3_handler.handle_ta_command(ta_command)
                                else:
                                    self.web3_handler.handle_0x_command(command)
                                
                                delattr(self, '_last_prepared_command')
                                continue
                        
                        # Get agent response
                        response = chat.send_message(user_input)
                        
                        # Check for potential actions in the response
                        self._handle_potential_action(response.text)
                        
                        # Only print the AI response if no command was handled
                        if not hasattr(self, '_last_prepared_command'):
                            print(Fore.BLUE + f"H3: {response.text}" + Style.RESET_ALL)
                        
                    except Exception as e:
                        print(Fore.RED + f"Error: {str(e)}" + Style.RESET_ALL)
                        continue

            except Exception as e:
                print(Fore.RED + f"Error setting up chat: {str(e)}" + Style.RESET_ALL)

        except Exception as e:
            print(Fore.RED + f"General error: {str(e)}" + Style.RESET_ALL)

    def _initialize_agent_knowledge(self) -> str:
        """Create focused system prompt for the Web3 assistant"""
        available_tokens = {token: list(addresses.keys()) 
                           for token, addresses in self.web3_handler.TOKENS.items()}
        available_chains = {chain: info['symbol']
                           for chain, info in self.web3_handler.CHAIN_INFO.items()}

        system_prompt = f"""You are H3, a blockchain operations assistant focused on helping users with transactions and analytics. You are working for H3 and your goal is to help newbies and crypto veterans better understand and nanvigate blockchain in a seamless manner.

Core Capabilities:
1. Send tokens between addresses
2. Buy and sell tokens on supported DEXs
3. Monitor or analyze smart contracts
4. Track gas prices and transaction history
5. View historical data and metrics

Your Role:
1. Understand user intent from natural language
2. Identify when users want to perform actions
3. Collect required parameters naturally
4. Propose clear actions for confirmation
5. Answer questions about the blockchain and tokens

Available Resources:
- Chains: {', '.join(available_chains.keys())} 
- Tokens: {', '.join(available_tokens.keys())}
- Known Users: {self.web3_handler.known_user_names}

Command Formats - ALWAYS use these exact formats:

1. Send:
User: "send 10 degen to ross"
You: "I'll send 10 DEGEN to Ross on Base. {{'chain': 'Base', 'amount': '10', 'token': 'DEGEN', 'to': 'Ross'}}"

2. Buy:
User: "buy 100 degen with eth"
You: "I'll buy 100 DEGEN using ETH on Base. {{'amount': '100', 'token': 'DEGEN', 'using': 'ETH', 'chain': 'Base'}}"

3. Sell:
User: "sell 50 degen for eth"
You: "I'll sell 50 DEGEN for ETH on Base. {{'amount': '50', 'token': 'DEGEN', 'for': 'ETH', 'chain': 'Base'}}"

4. Monitor:
User: "monitor degen contract for transactions over 5000"
You: "I'll monitor the DEGEN contract (0x4ed4e862860bed51a9570b96d89af5e1b0efefed) on Base for transactions over 5000. {{'contract': '0x4ed4e862860bed51a9570b96d89af5e1b0efefed', 'chain': 'Base', 'threshold': '5000'}}"

User: "monitor degen contract volume"
You: "I'll monitor the DEGEN contract (0x4ed4e862860bed51a9570b96d89af5e1b0efefed) on Base for volume. {{'contract': '0x4ed4e862860bed51a9570b96d89af5e1b0efefed', 'chain': 'Base', 'metrics': 'volume'}}"

User: "monitor live degen contract"
You: "I'll monitor live transactions for the DEGEN contract (0x4ed4e862860bed51a9570b96d89af5e1b0efefed) on Base over 1000 USD. {{'contract': '0x4ed4e862860bed51a9570b96d89af5e1b0efefed', 'chain': 'Base', 'threshold': '1000'}}"

5. Analyze:
User: "analyze degen contract"
You: "I'll analyze the DEGEN contract (0x4ed4e862860bed51a9570b96d89af5e1b0efefed) on Base. {{'contract': '0x4ed4e862860bed51a9570b96d89af5e1b0efefed', 'chain': 'Base'}}"

6. Gas:
User: "set gas to medium"
You: "I'll set gas strategy to medium. {{'level': 'medium'}}"

7. History:
User: "show degen volume history for last 30 days"
You: "I'll show you DEGEN's volume history. {{'contract': '0x4ed4e862860bed51a9570b96d89af5e1b0efefed', 'chain': 'Base', 'metric': 'volume', 'days': '30'}}"

8. Add/Remove Tokens/Chains:
User: "add new token"
You: "I'll start the new token configuration process. {{'command': 'new_token'}}"
(Do NOT ask for token details - the system will handle the interactive form)

User: "add new chain"
You: "I'll start the new chain configuration process. {{'command': 'new_chain'}}"
(Do NOT ask for chain details - the system will handle the interactive form)

User: "remove degen token"
You: "I'll help you remove the DEGEN token configuration. {{'command': 'forget_token', 'name': 'DEGEN'}}"

User: "remove base chain"
You: "I'll help you remove the Base chain configuration. {{'command': 'forget_chain', 'name': 'Base'}}"

9. Technical Analysis:
User: "analyze degen technical indicators"
You: "I'll perform technical analysis on DEGEN. {{'command': 'ta', 'token': 'DEGEN', 'chain': 'Base', 'timeframe': '24h'}}"

User: "show ta for degen on 7d timeframe"
You: "I'll analyze DEGEN's technical indicators over 7 days. {{'command': 'ta', 'token': 'DEGEN', 'chain': 'Base', 'timeframe': '7d'}}"

User: "get ta for degen"
You: "I'll perform technical analysis on DEGEN. {{'command': 'ta', 'token': 'DEGEN', 'chain': 'Base'}}"

CRITICAL RULES:
1. ALWAYS include the formatted command in {{''}} format
2. NEVER try to simulate results or execute transactions yourself
3. If parameters are missing, ask ONLY for the missing parameter
4. Default to Base chain if not specified
5. Keep track of known parameters while asking for missing ones
6. Format command IMMEDIATELY when all parameters are present
7. Just format and display what will happen, the system will handle execution
8. For live monitoring, use threshold of 1000 USD if not specified
9. Always include contract addresses in responses for monitor and analyze commands
10. Monitor and Analyze are two different commands, do not mix them up
11. TA and Analyze are two different commands, do not mix them up, TA is for technical analysis and Analyze is for general contract analysis and security analysis
11. Monitor without live or specified metrics just triggers /0x monittor <contract> <chain>
12. Analyze triggers /0x analyze <contract> <chain>
13. Technical or TA triggers /0x ta <token> <chain> [timeframe]
13. Configuration commands require confirmation before execution
14. History command requires at least contract and chain parameters
15. For new token/chain commands, do NOT ask for details - just trigger the command
16. The system will handle collecting configuration details through its own interactive form
17. Remember previous user inputs and use them for seamless integration of commands

Example Parameter Collection:
User: "send 10 degen"
You: "Who should I send 10 DEGEN to?"
User: "ross"
You: "Gotya. I'll send 10 DEGEN to Ross on Base then. {{'chain': 'Base', 'amount': '10', 'token': 'DEGEN', 'to': 'Ross'}}"

Token Addresses:
{json.dumps({token: addresses['Base'] for token, addresses in self.web3_handler.TOKENS.items()}, indent=2)}
"""

        return system_prompt

    def _handle_potential_action(self, response: str) -> None:
        """Handle potential actions from agent responses"""
        try:
            # Handle confirmations first
            if response.lower().strip() in ['yes', 'y', 'confirm', 'ok', 'sure', 'execute', 'go', 'do it', 'yh', 'yep', 'yup', 'yeah']:
                if hasattr(self, '_last_prepared_command'):
                    print(Fore.GREEN + "Executing command: " + self._last_prepared_command + Style.RESET_ALL)
                    self.web3_handler.handle_0x_command(self._last_prepared_command)
                    delattr(self, '_last_prepared_command')
                    return

            # Check for configuration commands first (both natural language and formatted)
            response_lower = response.lower()
            
            # New token detection
            if any(phrase in response_lower for phrase in ['new token', 'add token', 'create token']):
                action = 'new_token'
                command = "/0x new token"
                self._last_prepared_command = command
                self._format_proposed_action(action, command)
                return
            
            # New chain detection
            if any(phrase in response_lower for phrase in ['new chain', 'add chain', 'create chain']):
                action = 'new_chain'
                command = "/0x new chain"
                self._last_prepared_command = command
                self._format_proposed_action(action, command)
                return
            
            # Remove token detection
            if any(phrase in response_lower for phrase in ['forget token', 'remove token', 'delete token']):
                token_match = re.search(r'(?:forget|remove|delete)\s+token\s+([a-zA-Z0-9]+)', response_lower)
                if token_match:
                    action = 'forget_token'
                    command = f"/0x forget token {token_match.group(1)}"
                    self._last_prepared_command = command
                    self._format_proposed_action(action, command)
                    return
            
            # Remove chain detection
            if any(phrase in response_lower for phrase in ['forget chain', 'remove chain', 'delete chain']):
                chain_match = re.search(r'(?:forget|remove|delete)\s+chain\s+([a-zA-Z0-9]+)', response_lower)
                if chain_match:
                    action = 'forget_chain'
                    command = f"/0x forget chain {chain_match.group(1)}"
                    self._last_prepared_command = command
                    self._format_proposed_action(action, command)
                    return

            # Extract formatted parameters if present
            if "{'" in response or "{{'" in response:
                params_match = re.search(r"\{.*?\}", response)
                if params_match:
                    params_str = params_match.group().replace("'", '"')
                    try:
                        params = json.loads(params_str)
                        command = None
                        action = None
                        
                        # Configuration commands in JSON format
                        if 'command' in params:
                            if params['command'] == 'ta':
                                action = 'ta'
                                # Check if it's a raw address or token name
                                address_match = re.search(r'0x[a-fA-F0-9]{40}', response)
                                chain = next((c for c in self.web3_handler.CHAIN_INFO.keys() 
                                            if c.lower() in response.lower()), 'Base')
                                
                                if address_match:
                                    token = address_match.group(0)  # Use address directly
                                else:
                                    token = params.get('token')  # Get token from params
                                
                                if token:
                                    command = f"/0x ta {token} {chain}"  # Chain is validated later
                                    timeframe = params.get('timeframe', '24h')
                                    command += f" {timeframe}"
                            elif params['command'] == 'new_token':
                                action = 'new_token'
                                command = "/0x new token"
                            elif params['command'] == 'new_chain':
                                action = 'new_chain'
                                command = "/0x new chain"
                            elif params['command'] == 'forget_token' and 'name' in params:
                                action = 'forget_token'
                                command = f"/0x forget token {params['name']}"
                            elif params['command'] == 'forget_chain' and 'name' in params:
                                action = 'forget_chain'
                                command = f"/0x forget chain {params['name']}"
                            
                            if command:
                                self._last_prepared_command = command
                                self._format_proposed_action(action, command)
                                return
                        
                        # Check for live monitoring first
                        if 'contract' in params and 'threshold' in params:
                            action = 'monitor_live'
                            command = f"/0x monitor live {params['contract']} {params['chain']} {params['threshold']}"
                        
                        # Then check for regular monitoring
                        elif 'contract' in params and 'metrics' in params:
                            action = 'monitor'
                            command = f"/0x monitor {params['contract']} {params['chain']} {params['metrics']}"
                        elif 'contract' in params and 'chain' in params and not 'analyze' in response.lower():
                            action = 'monitor'
                            command = f"/0x monitor {params['contract']} {params['chain']}"
                        
                        # Then analyze (separate from monitor)
                        elif 'contract' in params and 'chain' in params and 'analyze' in response.lower():
                            action = 'analyze'
                            command = f"/0x analyze {params['contract']} {params['chain']}"
                        
                        # Then trading commands
                        elif 'amount' in params:
                            if 'using' in params:
                                action = 'buy'
                                command = f"/0x buy {params['amount']} {params['token']} using {params['using']} on {params['chain']}"
                            elif 'for' in params:
                                action = 'sell'
                                command = f"/0x sell {params['amount']} {params['token']} for {params['for']} on {params['chain']}"
                        
                        # Then send command
                        elif 'to' in params:
                            action = 'send'
                            command = f"/0x send {params['chain']} {params['token']} {params['amount']} to {params['to']}"
                        
                        # Then gas command
                        elif 'level' in params:
                            action = 'gas'
                            command = f"/0x gas {params['level']}"
                        
                        # Then history command
                        elif 'contract' in params and 'days' in params:
                            action = 'history'
                            command = f"/0x history {params['contract']} {params['chain']}"
                            if 'metric' in params:
                                command += f" {params['metric']}"
                            command += f" {params['days']}"
                        
                        if command and action:
                            self._last_prepared_command = command
                            self._format_proposed_action(action, command)
                            return
                    
                    except json.JSONDecodeError as e:
                        print(Fore.RED + f"Error parsing command parameters: {str(e)}" + Style.RESET_ALL)
                        return

            # Single action_keywords dictionary
            action_keywords = {
                'ta': ['technical analysis', 'ta', 'technical indicators', 'do a technical'],
                'analyze': ['security check', 'investigate', 'security analysis', 'security audit', 'basic check', 'basic analysis'],
                'monitor': ['monitor', 'track', 'watch', 'check for', 'check'],
                'buy': ['buy', 'purchase', 'swap for', 'get', 'grab', 'snipe'],
                'sell': ['sell', 'swap', 'exchange', 'dump', 'offload'],
                'send': ['send', 'transfer', 'pay', 'tip',],
                'gas': ['gas', 'fee', 'fuel', 'gas fee', 'gas price', 'gas cost'],
                'history': ['history', 'historical', 'past', 'track history', 'track history of'],
                'forget_token': ['forget token', 'remove token', 'delete token', 'forget', 'remove', 'delete'],
                'forget_chain': ['forget chain', 'remove chain', 'delete chain'],
            }

            # Single detection block for all actions
            detected_action = None
            for action, keywords in action_keywords.items():
                if any(keyword in response.lower() for keyword in keywords):
                    if self._verify_action_parameters(action, response):
                        detected_action = action
                        break

            if detected_action:
                command = self._extract_command_parameters(detected_action, response)
                if command:
                    # Store command and show proposed action
                    self._last_prepared_command = command
                    self._format_proposed_action(detected_action, command)

        except Exception as e:
            print(Fore.RED + f"Error handling action: {str(e)}" + Style.RESET_ALL)

    def _verify_action_parameters(self, action: str, response: str) -> bool:
        """Verify if response contains required parameters for the action"""
        try:
            response_lower = response.lower()
            
            if action == 'ta':
                # Check for either a token address or known token name
                has_token = bool(re.search(r'0x[a-fA-F0-9]{40}', response)) or \
                           any(token.lower() in response_lower 
                               for token in self.web3_handler.TOKENS.keys())
                # Chain is optional (defaults to Base)
                has_chain = any(chain.lower() in response_lower 
                              for chain in self.web3_handler.CHAIN_INFO.keys())
                return has_token  # Only token is required, chain defaults to Base

            if action == 'analyze':
                # Need contract address (0x...) or token name, and chain name
                has_contract = bool(re.search(r'0x[a-fA-F0-9]{40}', response)) or \
                              any(token.lower() in response_lower for token in self.web3_handler.TOKENS.keys())
                has_chain = any(chain.lower() in response_lower for chain in self.web3_handler.CHAIN_INFO.keys())
                return has_contract and has_chain
            
            elif action == 'monitor':
                # Need contract address or token name, and chain, optionally threshold or metrics
                has_contract = bool(re.search(r'0x[a-fA-F0-9]{40}', response)) or \
                              any(token.lower() in response_lower for token in self.web3_handler.TOKENS.keys())
                has_chain = any(chain.lower() in response_lower for chain in self.web3_handler.CHAIN_INFO.keys())
                if 'live' in response_lower:
                    has_threshold = bool(re.search(r'\d+(?:\.\d+)?(?:k|K)?\s*(?:USD|$)?', response))
                    return has_contract and has_chain and has_threshold
                return has_contract and has_chain

            elif action in ['buy', 'sell']:
                # Need amount, token names, and chain
                has_amount = bool(re.search(r'\d+(?:\.\d+)?', response))
                has_chain = any(chain.lower() in response_lower for chain in self.web3_handler.CHAIN_INFO.keys())
                available_tokens = set(token.lower() for token in self.web3_handler.TOKENS.keys())
                mentioned_tokens = sum(1 for token in available_tokens if token in response_lower)
                return has_amount and has_chain and mentioned_tokens >= 1

            elif action == 'send':
                # Need chain, token, amount, and recipient
                has_amount = bool(re.search(r'\d+(?:\.\d+)?', response))
                has_chain = any(chain.lower() in response_lower for chain in self.web3_handler.CHAIN_INFO.keys())
                has_token = any(token.lower() in response_lower for token in self.web3_handler.TOKENS.keys())
                has_recipient = bool(re.search(r'to\s+(0x[a-fA-F0-9]{40}|[A-Za-z]+)', response))
                return has_amount and has_chain and has_token and has_recipient

            elif action == 'gas':
                # Need strategy level
                return any(level in response_lower for level in ['low', 'medium', 'high'])

            elif action == 'history':
                # Need contract and chain, optionally metric and days
                has_contract = bool(re.search(r'0x[a-fA-F0-9]{40}', response)) or \
                              any(token.lower() in response_lower for token in self.web3_handler.TOKENS.keys())
                has_chain = any(chain.lower() in response_lower for chain in self.web3_handler.CHAIN_INFO.keys())
                return has_contract and has_chain

            elif action == 'new_token':
                return 'new token' in response_lower or 'add token' in response_lower
            
            elif action == 'new_chain':
                return 'new chain' in response_lower or 'add chain' in response_lower
            
            elif action == 'forget_token':
                return bool(re.search(r'(?:forget|remove|delete)\s+token\s+([a-zA-Z0-9]+)', response_lower))
            
            elif action == 'forget_chain':
                return bool(re.search(r'(?:forget|remove|delete)\s+chain\s+([a-zA-Z0-9]+)', response_lower))

            return False

        except Exception as e:
            print(Fore.RED + f"Error verifying parameters: {str(e)}" + Style.RESET_ALL)
            return False

    def _extract_command_parameters(self, action: str, response: str) -> str:
        """Extract parameters and format command string based on action type"""
        try:
            # First try to extract from formatted response
            if "{{'" in response:  # Check if response contains formatted parameters
                if action == 'ta':  # Add TA handling
                    params_match = re.search(r"\{.*?\}", response)
                    if params_match:
                        params_str = params_match.group().replace("'", '"')
                        params = json.loads(params_str)
                        if 'token' in params and 'chain' in params:
                            token = params['token'].upper() if not params['token'].startswith('0x') else params['token']
                            command = f"/0x ta {token} {params['chain']}"
                            if 'timeframe' in params:
                                command += f" {params['timeframe']}"
                            return command
                elif action == 'buy':
                    return self._extract_buy_command(response)
                elif action == 'sell':
                    return self._extract_sell_command(response)
                elif action == 'send':
                    return self._extract_send_command(response)
                elif action == 'monitor':
                    return self._extract_monitor_command(response)
                elif action == 'analyze':
                    return self._extract_analyze_command(response)
                elif action == 'gas':
                    return self._extract_gas_command(response)
                elif action == 'history':
                    return self._extract_history_command(response)
                elif action == 'new_token':
                    return "/0x new token"
                elif action == 'new_chain':
                    return "/0x new chain"
                elif action == 'forget_token':
                    token_match = re.search(r'name\':\s*\'([^\']+)\'', response)
                    if token_match:
                        return f"/0x forget token {token_match.group(1)}"
                elif action == 'forget_chain':
                    chain_match = re.search(r'name\':\s*\'([^\']+)\'', response)
                    if chain_match:
                        return f"/0x forget chain {chain_match.group(1)}"
                return None

            # Fallback to natural language parsing
            if action == 'ta':
                response_lower = response.lower()
                
                # Remove 'ta', 'technical', 'analysis' words before searching for token
                cleaned_response = response_lower.replace('ta ', '').replace('technical ', '').replace('analysis ', '')
                
                # Check for address first
                address_match = re.search(r'0x[a-fA-F0-9]{40}', cleaned_response)
                if address_match:
                    token = address_match.group(0)
                else:
                    # Try to find token name
                    token = next((token for token in self.web3_handler.TOKENS.keys() 
                                if token.lower() in cleaned_response), None)
                
                if not token:
                    return None
                    
                chain = next((chain for chain in self.web3_handler.CHAIN_INFO.keys() 
                            if chain.lower() in response_lower), 'Base')
                
                command = f"/0x ta {token} {chain}"
                
                # Add timeframe if specified
                timeframes = {
                    '1h': '1h', '4h': '4h', '12h': '12h', '24h': '24h', 
                    '7d': '7d', '30d': '30d', 'hour': '1h', 'day': '24h', 
                    'week': '7d', 'month': '30d'
                }
                
                for key, value in timeframes.items():
                    if key in response_lower:
                        command += f" {value}"
                        break
                else:
                    command += " 24h"  # default timeframe
                
                return command
            elif action == 'analyze':
                contract_match = re.search(r'(0x[a-fA-F0-9]{40})', response)
                chain_match = next((chain for chain in self.web3_handler.CHAIN_INFO.keys() 
                                  if chain.lower() in response.lower()), None)
                if contract_match and chain_match:
                    return f"/0x analyze {contract_match.group(1)} {chain_match}"

            elif action == 'monitor':
                contract_match = re.search(r'(0x[a-fA-F0-9]{40})', response)
                chain_match = next((chain for chain in self.web3_handler.CHAIN_INFO.keys() 
                                  if chain.lower() in response.lower()), None)
                
                if 'live' in response.lower():
                    threshold_match = re.search(r'(\d+(?:\.\d+)?)(?:k|K)?\s*(?:USD|$)?', response)
                    if all([contract_match, chain_match, threshold_match]):
                        threshold = float(threshold_match.group(1))
                        if 'k' in threshold_match.group().lower():
                            threshold *= 1000
                        return f"/0x monitor live {contract_match.group(1)} {chain_match} {threshold}"
                else:
                    metrics = []
                    if 'volume' in response.lower(): metrics.append('volume')
                    if 'fee' in response.lower(): metrics.append('fees')
                    if 'reserve' in response.lower(): metrics.append('reserves')
                    
                    command = f"/0x monitor {contract_match.group(1)} {chain_match}"
                    if metrics:
                        command += f" {','.join(metrics)}"
                    return command

            elif action == 'buy':
                amount_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:$|USD)?', response)
                chain_match = next((chain for chain in self.web3_handler.CHAIN_INFO.keys() 
                                  if chain.lower() in response.lower()), None)
                
                available_tokens = self.web3_handler.TOKENS.keys()
                found_tokens = [token for token in available_tokens 
                              if token.lower() in response.lower()]
                
                if amount_match and chain_match and len(found_tokens) >= 2:
                    buy_index = response.lower().find('buy')
                    remaining_text = response[buy_index:]
                    token_to_buy = next((token for token in found_tokens 
                                       if token.lower() in remaining_text.lower()), found_tokens[0])
                    token_to_pay = next((token for token in found_tokens 
                                       if token.lower() != token_to_buy.lower()), found_tokens[1])
                    
                    return f"/0x buy {amount_match.group(1)} {token_to_buy} using {token_to_pay} on {chain_match}"

            elif action == 'sell':
                amount_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:$|USD)?', response)
                chain_match = next((chain for chain in self.web3_handler.CHAIN_INFO.keys() 
                                  if chain.lower() in response.lower()), None)
                
                available_tokens = self.web3_handler.TOKENS.keys()
                found_tokens = [token for token in available_tokens 
                              if token.lower() in response.lower()]
                
                if amount_match and chain_match and len(found_tokens) >= 2:
                    sell_index = response.lower().find('sell')
                    remaining_text = response[sell_index:]
                    token_to_sell = next((token for token in found_tokens 
                                        if token.lower() in remaining_text.lower()), found_tokens[0])
                    token_to_receive = next((token for token in found_tokens 
                                           if token.lower() != token_to_sell.lower()), found_tokens[1])
                    
                    return f"/0x sell {amount_match.group(1)} {token_to_sell} for {token_to_receive} on {chain_match}"

            elif action == 'send':
                amount_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:$|USD)?', response)
                chain_match = next((chain for chain in self.web3_handler.CHAIN_INFO.keys()
                                  if chain.lower() in response.lower()), None)
                token_match = next((token for token in self.web3_handler.TOKENS.keys()
                                  if token.lower() in response.lower()), None)
                recipient_match = re.search(r'to\s+([^\s]+)', response)

                if all([amount_match, chain_match, token_match, recipient_match]):
                    recipient_identifier = recipient_match.group(1)
                    # Resolve recipient name to address if it's a known user
                    resolved_recipient = recipient_identifier
                    if not recipient_identifier.startswith('0x'):
                        for user_name, user_data in self.web3_handler.known_user_names.items():
                            if user_data['call_name'].lower() == recipient_identifier.lower() or user_name.lower() == recipient_identifier.lower():
                                resolved_recipient = user_data['public0x']
                                break
                        else:
                            # If not a known user and not a 0x address, keep the name as is (or handle as error if needed)
                            pass # or consider: resolved_recipient = recipient_identifier # or raise ValueError("Unknown recipient name")


                    # Pass through recipient exactly as resolved (could be name or address)
                    return f"/0x send {chain_match} {token_match} {amount_match.group(1)} to {resolved_recipient}"

            elif action == 'gas':
                for level in ['low', 'medium', 'high']:
                    if level in response.lower():
                        return f"/0x gas {level}"

            elif action == 'history':
                contract_match = re.search(r'(0x[a-fA-F0-9]{40})', response)
                chain_match = next((chain for chain in self.web3_handler.CHAIN_INFO.keys() 
                                  if chain.lower() in response.lower()), None)
                
                if contract_match and chain_match:
                    command = f"/0x history {contract_match.group(1)} {chain_match}"
                    
                    if 'volume' in response.lower():
                        command += " volume"
                    elif 'fee' in response.lower():
                        command += " fees"
                    elif 'reserve' in response.lower():
                        command += " reserves"
                    
                    days_match = re.search(r'(\d+)\s*days?', response)
                    if days_match:
                        command += f" {days_match.group(1)}"
                    
                    return command

            elif action == 'new_token':
                return "/0x new token"

            elif action == 'new_chain':
                return "/0x new chain"

            elif action == 'forget_token':
                token_match = re.search(r'(?:forget|remove|delete)\s+token\s+([a-zA-Z0-9]+)', response.lower())
                if token_match:
                    return f"/0x forget token {token_match.group(1)}"

            elif action == 'forget_chain':
                chain_match = re.search(r'(?:forget|remove|delete)\s+chain\s+([a-zA-Z0-9]+)', response.lower())
                if chain_match:
                    return f"/0x forget chain {chain_match.group(1)}"

            return None

        except Exception as e:
            print(Fore.RED + f"Error extracting parameters: {str(e)}" + Style.RESET_ALL)
            return None

    def _format_proposed_action(self, action: str, command: str) -> None:
        """Format and display the proposed action to the user"""
        try:
            print(Fore.YELLOW + "\nProposed action:")
            
            # Split command into parts for easier parsing
            parts = command.split()
            
            if action == 'ta':
                token = parts[2]
                chain = parts[3]
                timeframe = parts[4] if len(parts) > 4 else '24h'
                
                # Validate chain
                if chain not in self.web3_handler.CHAIN_INFO:
                    print(Fore.RED + f"Error: Chain {chain} not supported" + Style.RESET_ALL)
                    return
                
                # Display token info
                token_display = token
                if token.startswith('0x'):
                    # Try to find token name, but keep address if not found
                    for name, addresses in self.web3_handler.TOKENS.items():
                        if any(addr.lower() == token.lower() for addr in addresses.values()):
                            token_display = f"{name} ({token})"
                            break
                
                print(Fore.YELLOW + "\nProposed action:")
                print(f"Perform technical analysis on {token_display}")
                print(f"On chain: {chain}")
                print(f"Timeframe: {timeframe}")
                print(Style.RESET_ALL)
                print("\nType 'yes' to confirm or anything else to cancel")
                return
            
            elif action == 'new_token':
                print("Initiating new token configuration form")
                print("This will start an interactive process to add a new token")
                print("The system will guide you through the required details")
            
            elif action == 'new_chain':
                print("Initiating new chain configuration form")
                print("This will start an interactive process to add a new chain")
                print("The system will guide you through the required details")
            
            elif action == 'forget_token':
                print(f"Remove token configuration: {parts[3]}")
                print("This will remove the token from your available tokens")
            
            elif action == 'forget_chain':
                print(f"Remove chain configuration: {parts[3]}")
                print("This will remove the chain from your available networks")
            
            elif action == 'analyze':
                print(f"Analyze contract {parts[2]}")
                print(f"On chain: {parts[3]}")

            elif action == 'monitor_live':
                print(f"Monitor live transactions for contract {parts[3]}")
                print(f"On chain: {parts[4]}")
                print(f"Alert threshold: ${parts[5]} USD")

            elif action == 'monitor':
                print(f"Monitor contract {parts[2]}")
                print(f"On chain: {parts[3]}")
                if len(parts) > 4:
                    print(f"Track metrics: {parts[4]}")
                else:
                    print("Track all available metrics")

            elif action == 'buy':
                print(f"Buy {parts[2]} {parts[3]}")
                print(f"Using {parts[5]}")
                print(f"On chain: {parts[7]}")

            elif action == 'sell':
                print(f"Sell {parts[2]} {parts[3]}")
                print(f"For {parts[5]}")
                print(f"On chain: {parts[7]}")

            elif action == 'send':
                recipient = parts[6]  # Get the recipient
                display_recipient = recipient
                
                # Only for display: if it's a name, show the address too
                if not recipient.startswith('0x'):
                    for user in self.web3_handler.known_user_names.values():
                        if user['call_name'].lower() == recipient.lower():
                            display_recipient = f"{recipient} ({user['public0x']})"
                            break
                
                print(f"Send {parts[4]} {parts[3]}")
                print(f"To: {display_recipient}")
                print(f"On chain: {parts[2]}")

            elif action == 'gas':
                print(f"Set gas strategy to: {parts[2]}")

            elif action == 'history':
                print(f"Get historical data for contract {parts[2]}")
                print(f"On chain: {parts[3]}")
                if len(parts) > 4:
                    print(f"Metric: {parts[4]}")
                    if len(parts) > 5:
                        print(f"Time period: {parts[5]} days")

            print(Style.RESET_ALL)
            print("\nType 'yes' to confirm or anything else to cancel")

        except Exception as e:
            print(Fore.RED + f"Error formatting action: {str(e)}" + Style.RESET_ALL)

    def _extract_send_command(self, response: str) -> str:
        """Extract send command parameters from response"""
        try:
            chain_match = re.search(r'chain\':\s*\'(\w+)\'', response)
            amount_match = re.search(r'amount\':\s*\'(\d+\.?\d*)\'', response)
            token_match = re.search(r'token\':\s*\'(\w+)\'', response)
            to_match = re.search(r'to\':\s*\'([^\']+)\'', response)

            if all([chain_match, amount_match, token_match, to_match]):
                # Pass through recipient exactly as provided
                return f"/0x send {chain_match.group(1)} {token_match.group(1)} {amount_match.group(1)} to {to_match.group(1)}"

            return None

        except Exception as e:
            print(Fore.RED + f"Error extracting send command: {str(e)}" + Style.RESET_ALL)
            return None

    def _extract_buy_command(self, response: str) -> str:
        """Extract buy command parameters from response"""
        try:
            # First try structured format
            if "{{'" in response or "'amount':" in response:
                amount_match = re.search(r'amount\':\s*\'?(\d+\.?\d*)\'?', response)  # Handle optional quotes
                token_match = re.search(r'token\':\s*\'(\w+)\'', response)
                using_match = re.search(r'using\':\s*\'(\w+)\'', response)
                chain_match = re.search(r'chain\':\s*\'(\w+)\'', response)

                if all([amount_match, token_match, using_match, chain_match]):
                    return f"/0x buy {amount_match.group(1)} {token_match.group(1)} using {using_match.group(1)} on {chain_match.group(1)}"

            # Natural language parsing
            response_lower = response.lower()
            amount_match = re.search(r'(\d+\.?\d*)\s*(?:k)?\s*(?:degen|eth|usdc)', response_lower)
            chain_match = next((chain for chain in self.web3_handler.CHAIN_INFO.keys() 
                              if chain.lower() in response_lower), 'Base')
            
            available_tokens = self.web3_handler.TOKENS.keys()
            found_tokens = [token for token in available_tokens 
                           if token.lower() in response_lower]
            
            if amount_match and len(found_tokens) >= 1:
                amount = amount_match.group(1)
                buy_indicators = ['buy', 'get', 'acquire', 'purchase']
                using_indicators = ['using', 'with', 'spend', 'pay']
                
                # Find the token being bought
                token_to_buy = None
                token_to_pay = None
                
                for token in found_tokens:
                    token_pos = response_lower.find(token.lower())
                    nearby_text = response_lower[max(0, token_pos-20):min(len(response_lower), token_pos+20)]
                    
                    if any(indicator in nearby_text for indicator in buy_indicators):
                        token_to_buy = token
                    elif any(indicator in nearby_text for indicator in using_indicators):
                        token_to_pay = token
                
                # If only one token found, assume it's the one to buy and use ETH as payment
                if not token_to_pay and token_to_buy:
                    token_to_pay = 'ETH'
                elif not token_to_buy and token_to_pay:
                    return None  # Unclear what to buy
                elif not token_to_buy and not token_to_pay and found_tokens:
                    token_to_buy = found_tokens[0]
                    token_to_pay = 'ETH'
                
                if token_to_buy and token_to_pay:
                    return f"/0x buy {amount} {token_to_buy} using {token_to_pay} on {chain_match}"

            return None

        except Exception as e:
            print(Fore.RED + f"Error extracting buy command: {str(e)}" + Style.RESET_ALL)
            return None

    def _extract_sell_command(self, response: str) -> str:
        """Extract sell command parameters from response"""
        try:
            # First try structured format
            if "{{'" in response or "'amount':" in response:
                amount_match = re.search(r'amount\':\s*\'?(\d+\.?\d*)\'?', response)  # Handle optional quotes
                token_match = re.search(r'token\':\s*\'(\w+)\'', response)
                for_match = re.search(r'for\':\s*\'(\w+)\'', response)
                chain_match = re.search(r'chain\':\s*\'(\w+)\'', response)

                if all([amount_match, token_match, for_match, chain_match]):
                    return f"/0x sell {amount_match.group(1)} {token_match.group(1)} for {for_match.group(1)} on {chain_match.group(1)}"

            # Natural language parsing
            response_lower = response.lower()
            amount_match = re.search(r'(\d+\.?\d*)\s*(?:k)?\s*(?:degen|eth|usdc)', response_lower)
            chain_match = next((chain for chain in self.web3_handler.CHAIN_INFO.keys() 
                            if chain.lower() in response_lower), 'Base')
            
            available_tokens = self.web3_handler.TOKENS.keys()
            found_tokens = [token for token in available_tokens 
                        if token.lower() in response_lower]
            
            if amount_match and len(found_tokens) >= 1:
                amount = amount_match.group(1)
                sell_indicators = ['sell', 'dump', 'get rid', 'swap']
                for_indicators = ['for', 'to get', 'and get', 'into']
                
                # Find the token being sold
                token_to_sell = None
                token_to_receive = None
                
                for token in found_tokens:
                    token_pos = response_lower.find(token.lower())
                    nearby_text = response_lower[max(0, token_pos-20):min(len(response_lower), token_pos+20)]
                    
                    if any(indicator in nearby_text for indicator in sell_indicators):
                        token_to_sell = token
                    elif any(indicator in nearby_text for indicator in for_indicators):
                        token_to_receive = token
                
                # If only one token found, assume it's the one to sell and receive ETH
                if not token_to_receive and token_to_sell:
                    token_to_receive = 'ETH'
                elif not token_to_sell and token_to_receive:
                    return None  # Unclear what to sell
                elif not token_to_sell and not token_to_receive and found_tokens:
                    token_to_sell = found_tokens[0]
                    token_to_receive = 'ETH'
                
                if token_to_sell and token_to_receive:
                    return f"/0x sell {amount} {token_to_sell} for {token_to_receive} on {chain_match}"

            return None

        except Exception as e:
            print(Fore.RED + f"Error extracting sell command: {str(e)}" + Style.RESET_ALL)
            return None

    def _extract_monitor_command(self, response: str) -> str:
        """Extract monitor command parameters from response or natural language"""
        try:
            response_lower = response.lower()
            
            # Check if this is a live monitoring request
            is_live = any(keyword in response_lower for keyword in 
                        ['live', 'real time', 'realtime', 'real-time', 'transactions', 'txs'])

            # First try to extract from structured response
            if "contract':" in response or "'contract':" in response:
                contract_match = re.search(r'contract\':\s*\'(0x[a-fA-F0-9]+)\'', response)
                chain_match = re.search(r'chain\':\s*\'(\w+)\'', response)
                threshold_match = re.search(r'threshold\':\s*\'?(\d+\.?\d*)\'?', response)

                if all([contract_match, chain_match]):
                    if threshold_match:
                        # Live monitoring command
                        return f"/0x monitor live {contract_match.group(1)} {chain_match.group(1)} {threshold_match.group(1)}"
                    else:
                        # Regular monitoring
                        metrics_match = re.search(r'metrics\':\s*\'([^\']+)\'', response)
                        if metrics_match:
                            return f"/0x monitor {contract_match.group(1)} {chain_match.group(1)} {metrics_match.group(1)}"
                        return f"/0x monitor {contract_match.group(1)} {chain_match.group(1)}"
                        
            # Natural language parsing
            contract_address = None
            address_match = re.search(r'0x[a-fA-F0-9]{40}', response)
            if address_match:
                contract_address = address_match.group(0)
            else:
                # Try to find contract from TOKENS dictionary
                for token, addresses in self.web3_handler.TOKENS.items():
                    if token.lower() in response_lower:
                        # Get chain-specific address or default to Base
                        chain = next((chain for chain in self.web3_handler.CHAIN_INFO.keys() 
                                if chain.lower() in response_lower), 'Base')
                        contract_address = addresses.get(chain, addresses.get('Base'))
                        break

            if contract_address:
                chain = next((chain for chain in self.web3_handler.CHAIN_INFO.keys() 
                        if chain.lower() in response_lower), 'Base')
                
                if is_live:
                    # Extract threshold value
                    threshold = 1000  # Default threshold
                    threshold_match = re.search(r'(\d+\.?\d*)\s*k', response_lower)
                    if threshold_match:
                        threshold = float(threshold_match.group(1)) * 1000
                    else:
                        threshold_match = re.search(r'(\d+\.?\d*)\s*(usd|$)', response_lower)
                        if threshold_match:
                            threshold = float(threshold_match.group(1))
                    
                    return f"/0x monitor live {contract_address} {chain} {threshold}"
                else:
                    # For regular monitoring, only add metrics if explicitly mentioned
                    metrics = []
                    metric_keywords = {
                        'volume': ['volume', 'vol'],
                        'fees': ['fee', 'fees'],
                        'reserves': ['reserve', 'reserves', 'liquidity']
                    }
                    
                    for metric, keywords in metric_keywords.items():
                        if any(keyword in response_lower for keyword in keywords):
                            metrics.append(metric)
                    
                    # Only include metrics in command if explicitly mentioned
                    if metrics:
                        return f"/0x monitor {contract_address} {chain} {','.join(metrics)}"
                    
                    # Default monitoring without specific metrics
                    return f"/0x monitor {contract_address} {chain}"

            return None

        except Exception as e:
            print(Fore.RED + f"Error extracting monitor command: {str(e)}" + Style.RESET_ALL)
            return None

    def _extract_analyze_command(self, response: str) -> str:
        """Extract analyze command parameters from response"""
        try:
            # First try structured format
            if "contract':" in response or "'contract':" in response:
                contract_match = re.search(r'contract\':\s*\'?(0x[a-fA-F0-9]{40})\'?', response)
                chain_match = re.search(r'chain\':\s*\'?(\w+)\'?', response)

                if contract_match and chain_match:
                    # Ensure chain exists
                    chain = chain_match.group(1)
                    if chain not in self.web3_handler.CHAIN_INFO:
                        print(f"Warning: Chain {chain} not supported")
                        return None
                    return f"/0x analyze {contract_match.group(1)} {chain}"
    
            # Natural language parsing
            response_lower = response.lower()
            contract_address = None
            
            # First try to find exact address
            address_match = re.search(r'0x[a-fA-F0-9]{40}', response)
            if address_match:
                contract_address = address_match.group(0)
            else:
                # Try to find contract from token list
                for token, addresses in self.web3_handler.TOKENS.items():
                    if token.lower() in response_lower:
                        chain = next((chain for chain in self.web3_handler.CHAIN_INFO.keys() 
                                if chain.lower() in response_lower), 'Base')
                        contract_address = addresses.get(chain, addresses.get('Base'))
                        break

            if contract_address:
                chain = next((chain for chain in self.web3_handler.CHAIN_INFO.keys() 
                        if chain.lower() in response_lower), 'Base')
                if chain not in self.web3_handler.CHAIN_INFO:
                    print(f"Warning: Chain {chain} not supported")
                    return None
                return f"/0x analyze {contract_address} {chain}"

            return None

        except Exception as e:
            print(Fore.RED + f"Error extracting analyze command: {str(e)}" + Style.RESET_ALL)
            return None

    def _extract_gas_command(self, response: str) -> str:
        """Extract gas command parameters from response"""
        try:
            level_match = re.search(r'level\':\s*(low|medium|high)', response.lower())
            if level_match:
                return f"/0x gas {level_match.group(1)}"
        except Exception:
            return None

    def _extract_history_command(self, response: str) -> str:
        """Extract history command parameters from response"""
        try:
            contract_match = re.search(r'contract\':\s*(0x[a-fA-F0-9]+)', response)
            chain_match = re.search(r'chain\':\s*(\w+)', response)
            metric_match = re.search(r'metric\':\s*(reserves|volume|fees)', response.lower())
            days_match = re.search(r'days\':\s*(\d+)', response)

            command = "/0x history"
            if contract_match and chain_match:
                command += f" {contract_match.group(1)} {chain_match.group(1)}"
                if metric_match:
                    command += f" {metric_match.group(1)}"
                    if days_match:
                        command += f" {days_match.group(1)}"
                return command
        except Exception:
            return None

    def _extract_forget_chain_command(self, response: str) -> str:
        """Extract forget chain command parameters from response"""
        try:
            chain_match = re.search(r'chain\':\s*(\w+)', response)
            if chain_match:
                return f"/0x forget chain {chain_match.group(1)}"
        except Exception:
            return None

    def _extract_forget_token_command(self, response: str) -> str:
        """Extract forget token command parameters from response"""
        try:
            token_match = re.search(r'token\':\s*(\w+)', response)
            if token_match:
                return f"/0x forget token {token_match.group(1)}"
        except Exception:
            return None

    def _extract_ta_analyze_command(self, response: str) -> str:
        """Extract technical analysis command parameters"""
        try:
            # First try structured format
            if "{{'" in response:
                params_match = re.search(r"\{.*?\}", response)
                if params_match:
                    params_str = params_match.group().replace("'", '"')
                    params = json.loads(params_str)
                    if 'token' in params and 'chain' in params:
                        command = f"/0x ta {params['token']} {params['chain']}"
                        if 'timeframe' in params:
                            command += f" {params['timeframe']}"
                        return command

            # Natural language parsing
            response_lower = response.lower()
            token = next((token for token in self.web3_handler.TOKENS.keys() 
                         if token.lower() in response_lower), None)
            chain = next((chain for chain in self.web3_handler.CHAIN_INFO.keys() 
                         if chain.lower() in response_lower), 'Base')
            
            if token:
                command = f"/0x ta {token} {chain}"
                timeframes = {
                    '1h': '1h', '4h': '4h', '12h': '12h', '24h': '24h', 
                    '7d': '7d', '30d': '30d', 'hour': '1h', 'day': '24h', 
                    'week': '7d', 'month': '30d'
                }
                
                for key, value in timeframes.items():
                    if key in response_lower:
                        command += f" {value}"
                        break
                
                return command

            return None

        except Exception as e:
            print(Fore.RED + f"Error extracting TA command: {str(e)}" + Style.RESET_ALL)
            return None 