#H3 W3 Handler

import os
import re
import json
from decimal import Decimal
from dotenv import load_dotenv
from web3 import Web3
from colorama import Fore, Style
from kun import known_user_names
import time
import requests
from tabulate import tabulate as create_table
from datetime import datetime, timezone, timedelta
from goplus.token import Token
from typing import Dict, Optional, Any
import pandas as pd
import psycopg2
from psycopg2.extras import Json
import msvcrt
from web3_handler_agent import Web3AgentHandler
from web3_handler_x import Web3SocialHandler
import asyncio

# Load environment variables from .env
load_dotenv()

AGENT_PRIVATE_KEY = os.getenv("AGENT_PRIVATE_KEY")
BASE_RPC_URL = os.getenv("BASE_RPC_URL")
ETHEREUM_RPC_URL = os.getenv("ETHEREUM_RPC_URL")
POLYGON_RPC_URL = os.getenv("POLYGON_RPC_URL")
BASESCAN_API_KEY = os.getenv("BASESCAN_API_KEY")
QUICKINTEL_API_KEY = os.getenv("QUICKINTEL_API_KEY")
ETHERSCAN_API_KEY = os.getenv("ETHERSCAN_API_KEY")
POLYGONSCAN_API_KEY = os.getenv("POLYGONSCAN_API_KEY")

if not AGENT_PRIVATE_KEY or not BASE_RPC_URL or not ETHEREUM_RPC_URL or not POLYGON_RPC_URL:
    print(Fore.RED + "Error: Missing environment variables. Check your .env file.")
    exit()

web3_connection = None
gas_strategy = 'medium'

CHAIN_INFO = {
    'Base': {
        'chain_id': 8453,
        'rpc_url': BASE_RPC_URL,
        'symbol': 'ETH',
        'decimals': 18,
        'explorer_url': 'https://basescan.org',
        'explorer_api': 'https://api.basescan.org/api',
        'explorer_api_key': BASESCAN_API_KEY
    },
    'Ethereum': {
        'chain_id': 1,
        'rpc_url': ETHEREUM_RPC_URL,
        'symbol': 'ETH',
        'decimals': 18,
        'explorer_url': 'https://etherscan.io',
        'explorer_api': 'https://api.etherscan.io/api',
        'explorer_api_key': ETHERSCAN_API_KEY
    },
    'Polygon': {
        'chain_id': 137,
        'rpc_url': POLYGON_RPC_URL,
        'symbol': 'MATIC',
        'decimals': 18,
        'explorer_url': 'https://polygonscan.com',
        'explorer_api': 'https://api.polygonscan.com/api',
        'explorer_api_key': POLYGONSCAN_API_KEY
    },
}

TOKENS = {
    'Degen': {
        'Base': '0x4ed4e862860bed51a9570b96d89af5e1b0efefed',
        'Ethereum': '0xABCDEF1234567890ABCDEF1234567890ABCDEF12',
        'Polygon': '0x1234567890ABCDEF1234567890ABCDEF12345678'
    },
    'USDC': {
        'Base': '0x7F5c764cBc14f9669B88837ca1490cCa17c31607',
        'Ethereum': '0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606EB48',
        'Polygon': '0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174'
    },
}

TOKEN_ABI = [
    {
        "constant": True,
        "inputs": [],
        "name": "name",
        "outputs": [{"name": "", "type": "string"}],
        "payable": False,
        "stateMutability": "view",
        "type": "function"
    },
    {
        "constant": True,
        "inputs": [],
        "name": "decimals",
        "outputs": [{"name": "", "type": "uint8"}],
        "payable": False,
        "stateMutability": "view",
        "type": "function"
    },
    {
        "constant": True,
        "inputs": [],
        "name": "symbol",
        "outputs": [{"name": "", "type": "string"}],
        "payable": False,
        "stateMutability": "view",
        "type": "function"
    },
    {
        "constant": True,
        "inputs": [],
        "name": "totalSupply",
        "outputs": [{"name": "", "type": "uint256"}],
        "payable": False,
        "stateMutability": "view",
        "type": "function"
    },
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "payable": False,
        "stateMutability": "view",
        "type": "function"
    },
    {
        "constant": False,
        "inputs": [
            {"name": "_to", "type": "address"},
            {"name": "_value", "type": "uint256"}
        ],
        "name": "transfer",
        "outputs": [],
        "payable": False,
        "stateMutability": "nonpayable",
        "type": "function"
    },
    {
        "constant": False,
        "inputs": [
            {"name": "_spender", "type": "address"},
            {"name": "_value", "type": "uint256"}
        ],
        "name": "approve",
        "outputs": [{"name": "", "type": "bool"}],
        "payable": False,
        "stateMutability": "nonpayable",
        "type": "function"
    },
    {
        "anonymous": False,
        "inputs": [
            {
                "indexed": True,
                "name": "from",
                "type": "address"
            },
            {
                "indexed": True,
                "name": "to",
                "type": "address"
            },
            {
                "indexed": False,
                "name": "value",
                "type": "uint256"
            }
        ],
        "name": "Transfer",
        "type": "event"
    }
]

ROUTER_ABI = [
    {
        "inputs": [
            {"internalType": "uint256", "name": "amountOut", "type": "uint256"},
            {"internalType": "address[]", "name": "path", "type": "address[]"}
        ],
        "name": "getAmountsIn",
        "outputs": [{"internalType": "uint256[]", "name": "amounts", "type": "uint256[]"}],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [
            {"internalType": "uint256", "name": "amountIn", "type": "uint256"},
            {"internalType": "address[]", "name": "path", "type": "address[]"}
        ],
        "name": "getAmountsOut",
        "outputs": [{"internalType": "uint256[]", "name": "amounts", "type": "uint256[]"}],
        "stateMutability": "view",
        "type": "function"
    },
    # Swapping
    {
        "inputs": [
            {"internalType": "uint256", "name": "amountIn", "type": "uint256"},
            {"internalType": "uint256", "name": "amountOutMin", "type": "uint256"},
            {"internalType": "address[]", "name": "path", "type": "address[]"},
            {"internalType": "address", "name": "to", "type": "address"},
            {"internalType": "uint256", "name": "deadline", "type": "uint256"}
        ],
        "name": "swapExactTokensForTokens",
        "outputs": [{"internalType": "uint256[]", "name": "amounts", "type": "uint256[]"}],
        "stateMutability": "nonpayable",
        "type": "function"
    },
    {
        "inputs": [
            {"internalType": "uint256", "name": "amountOutMin", "type": "uint256"},
            {"internalType": "address[]", "name": "path", "type": "address[]"},
            {"internalType": "address", "name": "to", "type": "address"},
            {"internalType": "uint256", "name": "deadline", "type": "uint256"}
        ],
        "name": "swapExactETHForTokens",
        "outputs": [{"internalType": "uint256[]", "name": "amounts", "type": "uint256[]"}],
        "stateMutability": "payable",
        "type": "function"
    },
    {
        "inputs": [
            {"internalType": "uint256", "name": "amountIn", "type": "uint256"},
            {"internalType": "uint256", "name": "amountOutMin", "type": "uint256"},
            {"internalType": "address[]", "name": "path", "type": "address[]"},
            {"internalType": "address", "name": "to", "type": "address"},
            {"internalType": "uint256", "name": "deadline", "type": "uint256"}
        ],
        "name": "swapExactTokensForETH",
        "outputs": [{"internalType": "uint256[]", "name": "amounts", "type": "uint256[]"}],
        "stateMutability": "nonpayable",
        "type": "function"
    },
    {
        "inputs": [],
        "name": "factory",
        "outputs": [{"internalType": "address", "name": "", "type": "address"}],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [],
        "name": "WETH",
        "outputs": [{"internalType": "address", "name": "", "type": "address"}],
        "stateMutability": "view",
        "type": "function"
    }
]

class Web3Handler:
    def __init__(self, known_user_names=None):
        """Initialize Web3Handler with user data"""
        if known_user_names is not None:
            self.known_user_names = known_user_names
        else:
            self.known_user_names = {}
            self._load_known_users()
        self.web3_connection = None
        self.current_chain = None
        
        self.CHAIN_INFO = CHAIN_INFO.copy()
        self.TOKENS = TOKENS.copy()
        
        self.config_dir = os.path.dirname(os.path.abspath(__file__))
        
        self.gas_strategy = 'medium'
        self.AGENT_WALLET = {
            'private_key': AGENT_PRIVATE_KEY,
            'public_key': Web3.to_checksum_address('0x89A7f83Db9C1919B89370182002ffE5dfFc03e21')
        }
        
        # Database configuration
        self.db_config = {
            'dbname': 'token_monitoring',
            'user': 'postgres',
            'password': '2806',
            'host': 'localhost',
            'port': '5432'
        }
        self._init_database()
        self.agent_handler = Web3AgentHandler(self)
        self.social_handler = Web3SocialHandler(tokens=self.TOKENS)
        self.connect_to_chain('Base')

    def save_chain_config(self):
        """Save chain configuration to JSON file"""
        with open('chain_config.json', 'w') as f:
            json.dump(self.CHAIN_INFO, f, indent=4)

    def save_token_config(self):
        """Save token configuration to JSON file"""
        with open('token_config.json', 'w') as f:
            json.dump(self.TOKENS, f, indent=4)

    def add_chain(self):
        """Add a new chain configuration"""
        try:
            print(Fore.YELLOW + "\nAdding new chain configuration:")
            
            chain_name = input("Chain name: ").strip()
            if chain_name in self.CHAIN_INFO:
                print(Fore.RED + "Chain already exists!")
                return

            try:
                chain_id = int(input("Chain ID: ").strip())
                rpc_url = input("RPC URL: ").strip()
                symbol = input("Native token symbol: ").strip()
                explorer_url = input("Block explorer URL: ").strip()

                web3 = Web3(Web3.HTTPProvider(rpc_url))
                if not web3.is_connected():
                    raise ValueError("Unable to connect to RPC URL")

                self.CHAIN_INFO[chain_name] = {
                    'chain_id': chain_id,
                    'rpc_url': rpc_url,
                    'symbol': symbol,
                    'decimals': 18,
                    'explorer_url': explorer_url
                }

                self.save_chain_config()
                self._update_python_file_chain(chain_name)

                print(Fore.GREEN + f"\nChain {chain_name} added successfully!")

            except Exception as e:
                raise ValueError(f"Failed to add chain: {str(e)}")

        except Exception as e:
            raise ValueError(f"Failed to add chain: {str(e)}")

    def add_token(self):
        """Interactive token addition"""
        print(Fore.YELLOW + "\nAdding new token configuration:")
        
        token_name = input("Token name: ").strip()
        chain_name = input("Chain name: ").strip()
        
        if chain_name not in self.CHAIN_INFO:
            print(Fore.RED + f"Chain {chain_name} not supported!")
            return

        try:
            contract_address = input("Contract address: ").strip()
            contract_address = Web3.to_checksum_address(contract_address)
            
            web3 = Web3(Web3.HTTPProvider(self.CHAIN_INFO[chain_name]['rpc_url']))
            contract = web3.eth.contract(address=contract_address, abi=TOKEN_ABI)
            
            symbol = contract.functions.symbol().call()
            
            if token_name not in self.TOKENS:
                self.TOKENS[token_name] = {}
            
            self.TOKENS[token_name][chain_name] = contract_address
            self.TOKENS[token_name]['symbol'] = symbol
            
        
            print(Fore.GREEN + f"\nToken {token_name} ({symbol}) added successfully on {chain_name}!")

        except Exception as e:
            print(Fore.RED + f"Error adding token: {str(e)}")

    def connect_to_chain(self, chain_name):
        """Establish a connection to the specified blockchain."""
        if chain_name not in self.CHAIN_INFO:
            print(Fore.RED + f"Error: Chain '{chain_name}' not supported.")
            return False

        chain = self.CHAIN_INFO[chain_name]
        try:
            provider = Web3.HTTPProvider(chain['rpc_url'])
            self.web3_connection = Web3(provider)
            
            if self.web3_connection.is_connected():
                self.current_chain = chain_name
                return True
            else:
                print(Fore.RED + f"Failed to connect to {chain_name}")
                return False
            
        except Exception as e:
            print(Fore.RED + f"Error connecting to {chain_name}: {str(e)}")
            return False

    def get_gas_price(self):
        """Return gas price based on the current strategy (low, medium, high)."""
        if self.gas_strategy == 'low':
            return self.web3_connection.eth.gas_price * 0.8
        elif self.gas_strategy == 'high':
            return self.web3_connection.eth.gas_price * 1.5
        else:  # medium is default
            return self.web3_connection.eth.gas_price

    def set_gas_strategy(self, level):
        """Set the gas strategy for transactions."""
        if level in ['low', 'medium', 'high']:
            self.gas_strategy = level
            print(Fore.GREEN + f"Gas strategy set to {self.gas_strategy}.")
        else:
            print(Fore.RED + "Error: Invalid gas level. Choose 'low', 'medium', or 'high'.")

    def get_recipient_address(self, recipient_name):
        """Fetch recipient's public Ethereum address by matching full_name or call_name."""
        for user in self.known_user_names.values():
            if user['full_name'].lower() == recipient_name.lower() or user['call_name'].lower() == recipient_name.lower():
                return user['public0x']
        return None

    def confirm_transaction(self):
        """Ask the user for confirmation before committing the transaction."""
        print(Fore.LIGHTRED_EX + "Please confirm the transaction by typing or saying 'confirm' or cancel by typing 'cancel'.")
        user_input = input().strip().lower()
        if user_input == 'confirm':
            return True
        elif user_input == 'cancel':
            print(Fore.RED + "Transaction cancelled.")
            return False
        else:
            print(Fore.RED + "Invalid input. Transaction cancelled.")
            return False

    def get_transaction_url(self, chain_name, tx_hash):
        """Returns the appropriate URL for viewing the transaction based on the chain."""
        if chain_name in self.CHAIN_INFO and 'explorer_url' in self.CHAIN_INFO[chain_name]:
            base_url = self.CHAIN_INFO[chain_name]['explorer_url'].rstrip('/')
            return f"{base_url}/tx/{tx_hash}"
        return f"Unknown chain: {chain_name}"

    def send_tokens(self, chain, token_name, amount, recipient_address):
        """Send tokens to a recipient address."""
        if not self.connect_to_chain(chain):
            print(Fore.RED + f"Error: Failed to connect to {chain}.")
            return

        if token_name == '':
            token_name = self.CHAIN_INFO[chain]['symbol']

        chain_data = self.CHAIN_INFO[chain]

        print(Fore.LIGHTYELLOW_EX + f"Preparing to send {amount} {token_name} to {recipient_address} on {chain} network.")

        if not self.confirm_transaction():
            return

        try:
            if token_name == chain_data['symbol']:
                amount_in_wei = self.web3_connection.to_wei(amount, 'ether')
                transaction = {
                    'from': self.AGENT_WALLET['public_key'],
                    'to': recipient_address,
                    'value': amount_in_wei,
                    'gas': 21000,
                    'gasPrice': self.get_gas_price(),
                    'chainId': chain_data['chain_id'],
                }
            else:
                token_address = self.TOKENS.get(token_name, {}).get(chain)
                if not token_address:
                    print(Fore.RED + f"Error: Token '{token_name}' is not supported on {chain}.")
                    return

                token_contract = self.web3_connection.eth.contract(
                    address=Web3.to_checksum_address(token_address),
                    abi=TOKEN_ABI
                )
                amount_in_wei = self.web3_connection.to_wei(amount, 'ether')

                transaction = token_contract.functions.transfer(
                    recipient_address,
                    amount_in_wei
                ).build_transaction({
                    'from': self.AGENT_WALLET['public_key'],
                    'gas': 100000,
                    'gasPrice': self.get_gas_price(),
                    'nonce': self.web3_connection.eth.get_transaction_count(self.AGENT_WALLET['public_key']),
                    'chainId': chain_data['chain_id'],
                })

            signed_txn = self.web3_connection.eth.account.sign_transaction(
                transaction,
                private_key=self.AGENT_WALLET['private_key']
            )
            tx_hash = self.web3_connection.eth.send_raw_transaction(signed_txn.raw_transaction)

            tx_url = self.get_transaction_url(chain, self.web3_connection.to_hex(tx_hash))
            print(Fore.LIGHTGREEN_EX + f"Transaction sent! View it on explorer: {tx_url}")

        except Exception as e:
            print(Fore.RED + f"Error: Transaction failed: {str(e)}")
            print(Fore.RED + f"Error details: Chain: {chain}, Token: {token_name}, Amount: {amount}, Recipient Address: {recipient_address}")

    def handle_send_command(self, command, agent_voice_active=False, voice_mode_active=False, speak_response=None):
        """Handle the /send command logic."""
        try:
            match = re.match(r'(?:/send|/0x\s+send)\s+(\w+)\s+([\w|\'\']+)\s+(?:(\d+(\.\d+)?)\s+)?to\s+([^\s]+)', command)
            if not match:
                raise ValueError("Invalid command format. Use: /send <chain> <token|''> <amount> to <recipient>.")

            chain = match.group(1).capitalize()
            token_name = match.group(2).capitalize()
            amount_str = match.group(3)
            recipient_name = match.group(5)

            amount = None
            if amount_str:
                amount = float(amount_str)
            else:
                amount = 1

            if chain not in self.CHAIN_INFO:
                chain_matches = [c for c in self.CHAIN_INFO.keys() if c.lower() == chain.lower()]
                if chain_matches:
                    chain = chain_matches[0]
                else:
                    raise ValueError(f"Chain '{chain}' is not supported.")

            if token_name and token_name not in self.TOKENS:
                token_matches = [t for t in self.TOKENS.keys() if t.lower() == token_name.lower()]
                if token_matches:
                    token_name = token_matches[0]
                else:
                    raise ValueError(f"Token '{token_name}' is not supported.")

            if Web3.is_address(recipient_name):
                recipient_address = recipient_name
            else:
                recipient_address = self.get_recipient_address(recipient_name)

            if not recipient_address:
                raise ValueError(f"Recipient '{recipient_name}' not found or has no known public address.")

            self.send_tokens(chain, token_name, amount, recipient_address)

        except ValueError as ve:
            error_message = f"Error: {ve}"
            print(Fore.RED + error_message)
            if agent_voice_active or voice_mode_active and speak_response:
                speak_response(error_message)

    def handle_gas_command(self, command):
        """Handle the /send gas command."""
        try:
            args = command.split()
            if len(args) < 2:
                raise ValueError("Invalid format. Use: /send gas <low|medium|high>.")

            gas_level = args[2]
            self.set_gas_strategy(gas_level)

        except ValueError as ve:
            print(Fore.RED + f"Error: {ve}")

    def handle_receive_command(self, current_user=None):
        """Display wallet addresses and supported tokens/chains"""
        print(Fore.LIGHTMAGENTA_EX + "\nWallet Information & Supported Assets")
        print("=" * 50)

        if current_user and current_user in self.known_user_names:
            user_wallet = self.known_user_names[current_user]['public0x']
            print(Fore.LIGHTYELLOW_EX + f"\n{current_user}'s Wallet:")
            print(f"Address: {user_wallet}")
        
        print(Fore.LIGHTYELLOW_EX + "\nAgent's Wallet:")
        print(f"Address: {self.AGENT_WALLET['public_key']}")

        print(Fore.LIGHTYELLOW_EX + "\nSupported Chains:")
        for chain_name, chain_data in self.CHAIN_INFO.items():
            print(f"\n{chain_name}:")
            print(f"  Native Token: {chain_data['symbol']}")
            print(f"  Explorer: {chain_data['explorer_url']}")

        print(Fore.LIGHTYELLOW_EX + "\nSupported Tokens:")
        for chain_name in self.CHAIN_INFO.keys(): 
            print(f"\n{chain_name} Tokens:")
            chain_tokens = [token for token, data in self.TOKENS.items() 
                           if chain_name in data]
            for token in chain_tokens:
                contract = self.TOKENS[token].get(chain_name)
                print(f"  {token}: {contract}")

        print("\n" + "=" * 50)

    def parse_transaction_intent(self, command):
        """Parse user's natural language input into transaction parameters"""
        if not command:
            return None
        
        command = command.lower().strip()
        
        params = {
            'action': None,      
            'amount': None,      
            'token': None,       
            'chain': None,       
            'using_token': None, 
            'amount_is_target': False
        }

        chain_match = re.search(r'on\s+(\w+)', command)
        if chain_match and chain_match.group(1):
            chain_name = chain_match.group(1).capitalize()
            if chain_name in self.CHAIN_INFO:
                params['chain'] = chain_name

        if 'sell' in command:
            params['action'] = 'sell'
        elif 'buy' in command:
            params['action'] = 'buy'

        amount_patterns = [
            r'(all)(?:\s+my)?\s+(\w+)',
            r'(half)(?:\s+of)?\s+(?:my)?\s+(\w+)',
            r'(\d+(?:\.\d+)?%?)(?:\s+of)?\s+(?:my)?\s+(\w+)',
            r'(\d+(?:\.\d+)?)\s+(\w+)'
        ]

        for pattern in amount_patterns:
            match = re.search(pattern, command)
            if match:
                amount_str, token_name = match.groups()
                
                if amount_str == 'all':
                    params['amount'] = 'all'
                elif amount_str == 'half':
                    params['amount'] = '50%'
                elif '%' in amount_str:
                    params['amount'] = amount_str
                else:
                    try:
                        params['amount'] = float(amount_str)
                    except ValueError:
                        continue

                for trusted_token in self.TOKENS: 
                    if trusted_token.lower() == token_name.lower():
                        params['token'] = trusted_token
                        break
                
                for chain_name, chain_data in self.CHAIN_INFO.items():
                    if chain_data.get('symbol', '').lower() == token_name.lower():
                        params['token'] = chain_data['symbol']
                        break
                
                if params['token']:
                    break

        for pattern in [r'for\s+(\d+(?:\.\d+)?)\s+(\w+)', r'using\s+(\d+(?:\.\d+)?)\s+(\w+)']:
            match = re.search(pattern, command)
            if match:
                amount_str, token_name = match.groups()
                try:
                    params['amount'] = float(amount_str)
                    params['amount_is_target'] = True
                    
                    for chain_name, chain_data in self.CHAIN_INFO.items():
                        if chain_data.get('symbol', '').lower() == token_name.lower():
                            params['using_token'] = chain_data['symbol']
                            break
                    
                    if not params['using_token']:
                        for trusted_token in self.TOKENS:
                            if trusted_token.lower() == token_name.lower():
                                params['using_token'] = trusted_token
                                break
                except ValueError:
                    continue

        if not params['using_token']:
            for pattern in [r'for\s+(\w+)', r'using\s+(\w+)']:
                match = re.search(pattern, command)
                if match and match.group(1):
                    token_name = match.group(1)

                    for chain_name, chain_data in self.CHAIN_INFO.items():
                        if chain_data.get('symbol', '').lower() == token_name.lower():
                            params['using_token'] = chain_data['symbol']
                            break

                    if not params['using_token']:
                        for trusted_token in self.TOKENS:
                            if trusted_token.lower() == token_name.lower():
                                params['using_token'] = trusted_token
                                break
        return params

    def validate_and_complete_transaction(self, params):
        """Validate transaction parameters and prompt for missing information"""
        if not params:
            raise ValueError("Could not understand transaction intent. Please try again.")

        if not params['chain']:
            print(Fore.YELLOW + "\nAvailable chains:")
            for chain in self.CHAIN_INFO.keys():
                print(f"- {chain}")
            chain_input = input("Which chain would you like to use? ").strip()
            if chain_input.capitalize() in self.CHAIN_INFO:
                params['chain'] = chain_input.capitalize()
            else:
                raise ValueError(f"Unsupported chain: {chain_input}")

        if not params['token']:
            print(Fore.YELLOW + f"\nAvailable tokens on {params['chain']}:")
            available_tokens = [token for token, data in self.TOKENS.items() 
                              if params['chain'] in data]
            for token in available_tokens:
                print(f"- {token}")
            token_input = input("Which token would you like to trade? ").strip().upper()
            if token_input in [t.upper() for t in available_tokens]:
                params['token'] = next(t for t in available_tokens if t.upper() == token_input)
            else:
                raise ValueError(f"Unsupported token: {token_input}")

        if params['action'] in ['buy', 'sell'] and not params['using_token']:
            print(Fore.YELLOW + f"\nAvailable tokens to trade with:")

            available_tokens = [token for token, data in self.TOKENS.items() 
                              if params['chain'] in data and token != params['token']]
            
            native_token = self.CHAIN_INFO[params['chain']]['symbol']
            available_tokens.append(native_token)
            
            for token in available_tokens:
                print(f"- {token}")
            token_input = input(f"Which token would you like to {'pay with' if params['action'] == 'buy' else 'receive'}? ").strip().upper()
            
            if token_input in [t.upper() for t in available_tokens]:
                params['using_token'] = next(t for t in available_tokens if t.upper() == token_input)
            else:
                raise ValueError(f"Unsupported token: {token_input}")

        if not params['amount'] and params['amount'] != 0:
            amount_input = input("How much would you like to trade? (or 'all' for entire balance) ").strip()
            if amount_input.lower() == 'all':
                params['amount'] = 'all'
            else:
                try:
                    params['amount'] = float(amount_input)
                except ValueError:
                    raise ValueError("Invalid amount specified")
        return params

    def format_transaction_preview(self, params, price_data):
        """Format transaction details for user confirmation using tabulate"""
        
        if params['action'] not in ['buy', 'sell']:
            return ""

        quote_data = []
        if params['action'] == 'buy':
            quote_data.append(['You give:', f"{price_data['amount_in_formatted']} {params['using_token']}"])
            quote_data.append(['You get:', f"{price_data['amount_out_formatted']} {params['token']}"])
        else:
            quote_data.append(['You give:', f"{params['amount']} {params['token']}"])
            quote_data.append(['You get:', f"{price_data['amount_out_formatted']} {params['using_token']}"])

        try:
            if params['action'] == 'buy':
                exchange_rate = float(1/price_data['exchange_rate'])
                rate_str = f"1 {params['using_token']} = {exchange_rate:.6f} {params['token']}"
            else:
                exchange_rate = float(price_data['exchange_rate'])
                rate_str = f"1 {params['token']} = {exchange_rate:.6f} {params['using_token']}"
        except (TypeError, ZeroDivisionError):
            rate_str = "Unable to calculate"

        try:
            gas_limit = 250000
            gas_price_wei = float(self.get_gas_price())
            gas_price_gwei = float(self.web3_connection.from_wei(gas_price_wei, 'gwei'))
            estimated_gas_cost = float(gas_limit * gas_price_wei)
            gas_cost_in_native = float(self.web3_connection.from_wei(estimated_gas_cost, 'ether'))
            native_token = self.CHAIN_INFO[params['chain']]['symbol']
            native_token_usd_price = float(self.get_token_usd_price(native_token, params['chain']))
            gas_cost_usd = float(gas_cost_in_native * native_token_usd_price)

            network_data = [
                ['Gas Price:', f"{gas_price_gwei:.2f} Gwei"],
                ['Gas Limit:', f"{gas_limit:,} units"],
                ['Total Fee:', f"{gas_cost_in_native:.6f} {native_token} (${gas_cost_usd:.2f})"]
            ]
        except (TypeError, ValueError) as e:
            network_data = [['Status:', 'Unable to calculate network fee']]

        try:
            input_usd = float(price_data['usd_values']['input'])
            output_usd = float(price_data['usd_values']['output'])
            price_impact = ((output_usd - input_usd) / input_usd * 100) if input_usd != 0 else 0.0
            
            usd_data = [
                ['Input:', f"${input_usd:.2f}"],
                ['Output:', f"${output_usd:.2f}"],
                ['Network Fee:', f"${gas_cost_usd:.2f}"],
                ['Total Cost:', f"${(input_usd + gas_cost_usd):.2f}"],
                ['Price Impact:', f"{price_impact:.2f}%"]
            ]
        except (TypeError, ValueError, KeyError):
            usd_data = [['Status:', 'Unable to calculate USD values']]

        try:
            routes = [
                [f"• {route['name']}", route['router']]
                for route in price_data['all_quotes']['dexes']
            ]
        except (TypeError, KeyError):
            routes = [['Status:', 'Unable to fetch routes']]

        quote_table = create_table(quote_data, tablefmt="simple")
        network_table = create_table(network_data, tablefmt="simple")
        usd_table = create_table(usd_data, tablefmt="simple")
        routes_table = create_table(routes, tablefmt="simple")

        sections = [
            f"{Fore.CYAN}╔══ Transaction Preview ══════════════════════════{Style.RESET_ALL}",
            f"{Fore.GREEN}▸ Quote Details:{Style.RESET_ALL}",
            quote_table,
            f"\n{Fore.GREEN}▸ Exchange Rate:{Style.RESET_ALL}",
            rate_str,
            f"\n{Fore.GREEN}▸ Network Fee:{Style.RESET_ALL}",
            network_table,
            f"\n{Fore.GREEN}▸ USD Values:{Style.RESET_ALL}",
            usd_table,
            f"\n{Fore.GREEN}▸ Available Routes:{Style.RESET_ALL}",
            routes_table,
            f"{Fore.CYAN}╚════════════════════════════════════════════════{Style.RESET_ALL}"
        ]

        return "\n".join(str(section) for section in sections)

    def get_best_price(self, params):
        """Get best price across multiple DEXes with USD values"""
        try:

            if not self.web3_connection or not self.web3_connection.is_connected():
                if not self.connect_to_chain(params['chain']):
                    raise ValueError(f"Failed to connect to {params['chain']}")

            router = self.get_dex_router(params['chain'])
            
            token_address = Web3.to_checksum_address(self.TOKENS[params['token']][params['chain']])
            using_token_address = (self.get_weth_address(params['chain']) 
                                 if params['using_token'] == self.CHAIN_INFO[params['chain']]['symbol']
                                 else Web3.to_checksum_address(self.TOKENS[params['using_token']][params['chain']]))

            if params['action'] == 'buy':
                # Get token decimals
                token_contract = self.web3_connection.eth.contract(
                    address=token_address,
                    abi=TOKEN_ABI
                )
                token_decimals = token_contract.functions.decimals().call()
                amount_out = int(float(params['amount']) * (10 ** token_decimals))
                amounts = router.functions.getAmountsIn(
                    amount_out,
                    [using_token_address, token_address]
                ).call()
                
                amount_in = amounts[0]
                
                amount_in_formatted = Web3.from_wei(amount_in, 'ether')
                amount_out_formatted = float(params['amount'])
                
                eth_price = self.get_token_usd_price('ETH', params['chain'])
                input_usd = float(amount_in_formatted) * eth_price
                output_usd = input_usd

                return {
                    'source': 'DEX',
                    'amount_in': amount_in,
                    'amount_in_formatted': amount_in_formatted,
                    'amount_out': amount_out,
                    'amount_out_formatted': amount_out_formatted,
                    'exchange_rate': float(amount_in_formatted) / float(amount_out_formatted),
                    'decimals': {
                        'from': 18,
                        'to': token_decimals
                    },
                    'usd_values': {
                        'input': input_usd,
                        'output': output_usd
                    },
                    'quote': {
                        'router': router.address,
                        'path': [using_token_address, token_address]
                    },
                    'all_quotes': {
                        'dexes': [{
                            'name': 'BaseSwap',
                            'router': router.address
                        }]
                    }
                }
            else:
                token_contract = self.web3_connection.eth.contract(
                    address=token_address,
                    abi=TOKEN_ABI
                )
                token_decimals = token_contract.functions.decimals().call()
                
                amount_in = int(float(params['amount']) * (10 ** token_decimals))

                amounts = router.functions.getAmountsOut(
                    amount_in,
                    [token_address, using_token_address]
                ).call()
                
                amount_out = amounts[1]

                amount_in_formatted = float(params['amount'])
                amount_out_formatted = Web3.from_wei(amount_out, 'ether')

                exchange_rate = float(amount_out_formatted) / float(amount_in_formatted)

                eth_price = self.get_token_usd_price('ETH', params['chain'])
                output_usd = float(amount_out_formatted) * eth_price
                input_usd = output_usd

                return {
                    'source': 'DEX',
                    'amount_in': amount_in,
                    'amount_in_formatted': amount_in_formatted,
                    'amount_out': amount_out,
                    'amount_out_formatted': amount_out_formatted,
                    'exchange_rate': exchange_rate,
                    'decimals': {
                        'from': token_decimals,
                        'to': 18
                    },
                    'usd_values': {
                        'input': input_usd,
                        'output': output_usd
                    },
                    'quote': {
                        'router': router.address,
                        'path': [token_address, using_token_address]
                    },
                    'all_quotes': {
                        'dexes': [{
                            'name': 'UniswapV2',
                            'router': router.address
                        }]
                    }
                }

        except Exception as e:
            raise ValueError(f"Failed to get price: {str(e)}")

    def execute_buy(self, params):
        """Execute a buy transaction with additional validation"""
        try:
            if not self.connect_to_chain(params['chain']):
                raise ValueError(f"Failed to connect to {params['chain']}")

            price_quote = self.get_best_price(params)
            
            token_address = Web3.to_checksum_address(self.TOKENS[params['token']][params['chain']])
            using_token_address = (self.get_weth_address(params['chain']) 
                                 if params['using_token'] == self.CHAIN_INFO[params['chain']]['symbol']
                                 else Web3.to_checksum_address(self.TOKENS[params['using_token']][params['chain']]))
            
            router = self.get_dex_router(params['chain'])

            slippage = 0.005
            amount_out_min = int(price_quote['amount_out'] * (1 - slippage))
            deadline = int(time.time()) + 300

            if params['using_token'] == self.CHAIN_INFO[params['chain']]['symbol']:
                # Check ETH balance
                balance = self.web3_connection.eth.get_balance(self.AGENT_WALLET['public_key'])
                if balance < price_quote['amount_in']:
                    raise ValueError(f"Insufficient ETH balance. Need {Web3.from_wei(price_quote['amount_in'], 'ether')} ETH")

                swap_tx = router.functions.swapExactETHForTokens(
                    amount_out_min,
                    [using_token_address, token_address],
                    self.AGENT_WALLET['public_key'],
                    deadline
                ).build_transaction({
                    'from': self.AGENT_WALLET['public_key'],
                    'value': price_quote['amount_in'],
                    'gas': 250000,
                    'gasPrice': self.get_gas_price(),
                    'nonce': self.web3_connection.eth.get_transaction_count(self.AGENT_WALLET['public_key']),
                    'chainId': self.web3_connection.eth.chain_id
                })

            else:
                token_contract = self.web3_connection.eth.contract(
                    address=using_token_address,
                    abi=TOKEN_ABI
                )
                
                balance = token_contract.functions.balanceOf(self.AGENT_WALLET['public_key']).call()
                if balance < price_quote['amount_in']:
                    raise ValueError(f"Insufficient {params['using_token']} balance")

                allowance = token_contract.functions.allowance(
                    self.AGENT_WALLET['public_key'],
                    router.address
                ).call()
                
                if allowance < price_quote['amount_in']:
                    approve_tx = token_contract.functions.approve(
                        router.address,
                        price_quote['amount_in']
                    ).build_transaction({
                        'from': self.AGENT_WALLET['public_key'],
                        'gas': 100000,
                        'gasPrice': self.get_gas_price(),
                        'nonce': self.web3_connection.eth.get_transaction_count(self.AGENT_WALLET['public_key']),
                        'chainId': self.web3_connection.eth.chain_id
                    })
                    
                    signed_tx = self.web3_connection.eth.account.sign_transaction(
                        approve_tx,
                        private_key=self.AGENT_WALLET['private_key']
                    )
                    tx_hash = self.web3_connection.eth.send_raw_transaction(signed_tx.raw_transaction)
                    self.web3_connection.eth.wait_for_transaction_receipt(tx_hash)

                # Execute token swap
                swap_tx = router.functions.swapExactTokensForTokens(
                    price_quote['amount_in'],
                    amount_out_min,
                    [using_token_address, token_address],
                    self.AGENT_WALLET['public_key'],
                    deadline
                ).build_transaction({
                    'from': self.AGENT_WALLET['public_key'],
                    'gas': 250000,
                    'gasPrice': self.get_gas_price(),
                    'nonce': self.web3_connection.eth.get_transaction_count(self.AGENT_WALLET['public_key']),
                    'chainId': self.web3_connection.eth.chain_id
                })

            signed_tx = self.web3_connection.eth.account.sign_transaction(
                swap_tx,
                private_key=self.AGENT_WALLET['private_key']
            )
            tx_hash = self.web3_connection.eth.send_raw_transaction(signed_tx.raw_transaction)
            receipt = self.web3_connection.eth.wait_for_transaction_receipt(tx_hash)

            if receipt['status'] == 1:
                success_message = (
                    f"\nBought {price_quote['amount_out_formatted']} {params['token']} "
                    f"using {price_quote['amount_in_formatted']} {params['using_token']} "
                    f"at rate 1 {params['using_token']} = {1/price_quote['exchange_rate']:.8f} {params['token']} "
                    f"via UniswapV2 pool"
                )
                print(Fore.GREEN + success_message)
                print(f"View on explorer: {self.CHAIN_INFO[params['chain']]['explorer_url']}/tx/{self.web3_connection.to_hex(tx_hash)}")
            else:
                raise ValueError("Swap transaction failed!")

        except Exception as e:
            raise ValueError(f"Buy transaction failed: {str(e)}")

    def execute_sell(self, params):
        """Execute a sell transaction on DEX"""
        try:
            if not self.connect_to_chain(params['chain']):
                raise ValueError(f"Failed to connect to {params['chain']}")

            price_quote = self.get_best_price(params)
            
            token_address = Web3.to_checksum_address(self.TOKENS[params['token']][params['chain']])
            using_token_address = (self.get_weth_address(params['chain']) 
                                 if params['using_token'] == self.CHAIN_INFO[params['chain']]['symbol']
                                 else Web3.to_checksum_address(self.TOKENS[params['using_token']][params['chain']]))
            
            router = self.get_dex_router(params['chain'])
            
            token_contract = self.web3_connection.eth.contract(
                address=token_address,
                abi=TOKEN_ABI
            )

            decimals = token_contract.functions.decimals().call()
            amount_in_wei = int(params['amount'] * (10 ** decimals))
            
            slippage = 0.005
            min_tokens_out = int(price_quote['amount_out'] * (1 - slippage))
            deadline = int(time.time()) + 300

            approve_tx = token_contract.functions.approve(
                router.address,
                amount_in_wei
            ).build_transaction({
                'from': self.AGENT_WALLET['public_key'],
                'gas': 100000,
                'gasPrice': self.get_gas_price(),
                'nonce': self.web3_connection.eth.get_transaction_count(self.AGENT_WALLET['public_key']),
                'chainId': self.web3_connection.eth.chain_id
            })

            signed_approve = self.web3_connection.eth.account.sign_transaction(
                approve_tx,
                private_key=self.AGENT_WALLET['private_key']
            )
            
            try:
                raw_tx = signed_approve.raw_transaction
            except AttributeError:
                raw_tx = signed_approve.rawTransaction
            
            tx_hash = self.web3_connection.eth.send_raw_transaction(raw_tx)
            receipt = self.web3_connection.eth.wait_for_transaction_receipt(tx_hash)
            
            if receipt['status'] != 1:
                raise ValueError("Token approval failed")

            print(Fore.GREEN + "Token approval successful")

            swap_tx = router.functions.swapExactTokensForETH(
                amount_in_wei,
                min_tokens_out,
                [token_address, self.get_weth_address(params['chain'])],
                self.AGENT_WALLET['public_key'],
                deadline
            ).build_transaction({
                'from': self.AGENT_WALLET['public_key'],
                'gas': 250000,
                'gasPrice': self.get_gas_price(),
                'nonce': self.web3_connection.eth.get_transaction_count(self.AGENT_WALLET['public_key']),
                'chainId': self.web3_connection.eth.chain_id
            })

            signed_tx = self.web3_connection.eth.account.sign_transaction(
                swap_tx,
                private_key=self.AGENT_WALLET['private_key']
            )
            
            try:
                raw_tx = signed_tx.raw_transaction
            except AttributeError:
                raw_tx = signed_tx.rawTransaction
            
            tx_hash = self.web3_connection.eth.send_raw_transaction(raw_tx)
            receipt = self.web3_connection.eth.wait_for_transaction_receipt(tx_hash)

            if receipt['status'] == 1:
                success_message = (
                    f"\nSold {price_quote['amount_in_formatted']} {params['token']} "
                    f"for {price_quote['amount_out_formatted']} {params['using_token']} "
                    f"at rate 1 {params['token']} = {price_quote['exchange_rate']} {params['using_token']} "
                    f"via UniswapV2 pool"
                )
                print(Fore.GREEN + success_message)
                print(f"View on explorer: {self.CHAIN_INFO[params['chain']]['explorer_url']}/tx/{self.web3_connection.to_hex(tx_hash)}")
            else:
                raise ValueError("Swap transaction failed!")

        except Exception as e:
            raise ValueError(f"Sell transaction failed: {str(e)}")

    def get_token_price(self, token1, token2, chain):
        """Get token price from DEX"""
        try:
            router = self.get_dex_router(chain)
            amount_in = Web3.to_wei(1, 'ether')

            path = [
                self.TOKENS[token1][chain] if token1 != self.CHAIN_INFO[chain]['symbol'] 
                else self.get_weth_address(chain),
                self.TOKENS[token2][chain] if token2 != self.CHAIN_INFO[chain]['symbol']
                else self.get_weth_address(chain)
            ]

            amounts_out = router.functions.getAmountsOut(amount_in, path).call()
            price = amounts_out[1] / amounts_out[0]

            return {
                'price': price,
                'path': path
            }

        except Exception as e:
            raise ValueError(f"Failed to get token price: {str(e)}")

    def get_dex_router(self, chain):
        """Get DEX router contract based on chain with specific configurations"""

        ROUTER_CONFIGS = {
            'Base': {
                'address': '0x327Df1E6de05895d2ab08513aaDD9313Fe505d86',
                'name': 'BaseSwap',
                'factory': '0xFDa619b6d20975be80A10332cD39b9a4b0FAa8BB'
            },
            'Ethereum': {
                'address': '0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D',
                'name': 'Uniswap V2',
                'factory': '0x5C69bEe701ef814a2B6a3EDD4B1652CB9cc5aA6f'
            },
            'Polygon': {
                'address': '0xa5E0829CaCEd8fFDD4De3c43696c57F7D7A678ff',
                'name': 'QuickSwap',
                'factory': '0x5757371414417b8C6CAad45bAeF941aBc7d3Ab32'
            }
        }

        config = ROUTER_CONFIGS.get(chain)
        if not config:
            raise ValueError(f"No DEX configuration for chain {chain}")

        router = self.web3_connection.eth.contract(
            address=Web3.to_checksum_address(config['address']),
            abi=ROUTER_ABI
        )

        try:
            factory_address = router.functions.factory().call()
            if factory_address.lower() != config['factory'].lower():
                raise ValueError(f"Router factory mismatch on {chain}")
        except Exception as e:
            raise ValueError(f"Router verification failed on {chain}: {str(e)}")

        return router

    def get_token_contract(self, token, chain):
        """Get token contract instance"""
        if token == self.CHAIN_INFO[chain]['symbol']:
            return None

        token_address = self.TOKENS.get(token, {}).get(chain)
        if not token_address:
            raise ValueError(f"Token {token} not supported on {chain}")

        return self.web3_connection.eth.contract(
            address=Web3.to_checksum_address(token_address),
            abi=TOKEN_ABI
        )

    def get_weth_address(self, chain):
        """Get wrapped native token address for the chain"""
        WETH_ADDRESSES = {
            'Base': '0x4200000000000000000000000000000000000006',
            'Ethereum': '0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2',
            'Polygon': '0x0d500B1d8E8eF31E21C99d1Db9A6444d3ADf1270'
        }

        weth_address = WETH_ADDRESSES.get(chain)
        if not weth_address:
            raise ValueError(f"No WETH address configured for chain {chain}")

        return Web3.to_checksum_address(weth_address)

    def handle_0x_command(self, command, agent_voice_active=False, voice_mode_active=False, speak_response=None):
        """Handle /0x commands"""
        try:
            if not command:
                raise ValueError("Empty command received")
            
            parts = command.lower().split()
            if len(parts) < 2:
                raise ValueError("Invalid command format")
            
            subcommand = parts[1]
            args = ' '.join(parts[2:]) if len(parts) > 2 else ""

            if subcommand == "chat":
                self.chat_with_agent(args if args else None)
                return
            
            if subcommand in ["buy", "sell"]:
                params = self.parse_transaction_intent(command)
                if not params:
                    raise ValueError("Could not understand transaction intent")

                params = self.validate_and_complete_transaction(params)
                price_data = self.get_best_price(params)
                
                if price_data:
                    preview_text = self.format_transaction_preview(params, price_data)
                    print(preview_text)

                    if self.confirm_transaction():
                        if subcommand == "buy":
                            self.execute_buy(params)
                        else:
                            self.execute_sell(params)

            elif subcommand == "monitor":
                if len(parts) < 4:
                    raise ValueError("Use: /0x monitor <contract_address> <chain> [metrics] or /0x monitor live <contract_address> <chain> <threshold>")
                
                if parts[2].lower() == "live":
                    if len(parts) < 6:
                        raise ValueError("Use: /0x monitor live <contract_address> <chain> <threshold>")
                    try:
                        address = Web3.to_checksum_address(parts[3])
                    except ValueError:
                        raise ValueError(f"Invalid contract address: {parts[3]}")
                    
                    chain = parts[4].capitalize()
                    if chain not in self.CHAIN_INFO:
                        supported_chains = ", ".join(self.CHAIN_INFO.keys())
                        raise ValueError(f"Chain '{chain}' not supported. Available chains: {supported_chains}")
                    
                    try:
                        threshold = float(parts[5])
                    except ValueError:
                        raise ValueError("Threshold must be a number")
                    
                    self.monitor_live_transactions(address, chain, threshold)
                else:
                    try:
                        # Convert to checksum address
                        address = Web3.to_checksum_address(parts[2])
                    except ValueError:
                        raise ValueError(f"Invalid contract address: {parts[2]}")
                    
                    chain = parts[3].capitalize()
                    
                    # Validate chain
                    if chain not in self.CHAIN_INFO:
                        supported_chains = ", ".join(self.CHAIN_INFO.keys())
                        raise ValueError(f"Chain '{chain}' not supported. Available chains: {supported_chains}")
                    
                    # Parse optional metrics
                    metrics = None
                    if len(parts) > 4:
                        metrics = parts[4].split(',')
                    
                    data = self.monitor_token(address, chain, metrics)
                    if data:
                        self._display_monitoring_data(data)
                    else:
                        raise ValueError("Failed to monitor token")

            elif subcommand == "send":
                self.handle_send_command(command, agent_voice_active, voice_mode_active, speak_response)
            elif subcommand == "receive":
                self.handle_receive_command()
            elif subcommand == "gas":
                if not args:
                    raise ValueError("Gas level not specified. Use: /0x gas <low|medium|high>")
                self.handle_gas_command(command)
                
            elif subcommand == "new":
                if len(parts) < 3:
                    raise ValueError("Use: /0x new chain|token")
                if parts[2] == "chain":
                    self.add_chain_interactive()
                elif parts[2] == "token":
                    self.add_token_interactive()
                else:
                    raise ValueError("Use: /0x new chain|token")
                
            elif subcommand == "forget":
                if len(parts) < 4:
                    raise ValueError("Use: /0x forget chain|token <name>")
                
                target_type = parts[2]
                target_name = ' '.join(parts[3:])
                
                if target_type == "chain":
                    self.forget_chain(target_name)
                elif target_type == "token":
                    self.forget_token(target_name)
                else:
                    raise ValueError("Use: /0x forget chain|token <name>")
            elif subcommand == "analyze":
                if len(parts) < 4:
                    raise ValueError("Use: /0x analyze <contract_address> <chain>")
                address = parts[2]
                chain = parts[3]
                self.analyze_contract(address, chain)
            elif subcommand == "history":
                self.handle_history_command(parts)
            elif subcommand == "twitter":
                if len(parts) < 3:
                    raise ValueError("Token symbol required. Use: /0x twitter <token_symbol>")
                self.handle_twitter_command(parts)
            elif subcommand == "ta":
                if len(parts) < 3:  # Need at least /0x ta token
                    raise ValueError("Use: /0x ta <token/address> [chain] [timeframe]")
                ta_args = ' '.join(parts[2:])  # Remove '/0x ta' prefix
                self.handle_ta_command(ta_args)
            else:
                raise ValueError("Invalid command. Use /0x followed by: buy, sell, send, gas, receive, new, forget, analyze, monitor, or twitter")

        except Exception as e:
            error_message = f"Error: {str(e)}"
            print(Fore.RED + error_message)
            if agent_voice_active or voice_mode_active and speak_response:
                speak_response(error_message)

    def get_token_usd_price(self, token_symbol, chain):
        """Get token price in USD using price feeds"""
        try:
            token_id = self.get_coingecko_id(token_symbol, chain)
            response = requests.get(
                f"https://api.coingecko.com/api/v3/simple/price",
                params={
                    'ids': token_id,
                    'vs_currencies': 'usd'
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                if token_id in data and 'usd' in data[token_id]:
                    return float(data[token_id]['usd'])
            
            print(f"Warning: Could not get USD price for {token_symbol}, using fallback price")
            return self.get_fallback_price(token_symbol)

        except Exception as e:
            print(f"Warning: Failed to get USD price for {token_symbol}: {str(e)}")
            return self.get_fallback_price(token_symbol)

    def get_fallback_price(self, token_symbol):
        """Fallback prices when API fails"""
        FALLBACK_PRICES = {
            'ETH': 2000.0,
            'DEGEN': 0.01,
        }
        return FALLBACK_PRICES.get(token_symbol.upper(), 0.0)

    def execute_buy(self, params):
        """Execute a buy transaction with additional validation"""
        try:
            if not self.connect_to_chain(params['chain']):
                raise ValueError(f"Failed to connect to {params['chain']}")

            price_quote = self.get_best_price(params)
            
            token_address = Web3.to_checksum_address(self.TOKENS[params['token']][params['chain']])
            using_token_address = (self.get_weth_address(params['chain']) 
                                 if params['using_token'] == self.CHAIN_INFO[params['chain']]['symbol']
                                 else Web3.to_checksum_address(self.TOKENS[params['using_token']][params['chain']]))
            
            router = self.get_dex_router(params['chain'])
            
            slippage = 0.005
            amount_out_min = int(price_quote['amount_out'] * (1 - slippage))
            deadline = int(time.time()) + 300

            if params['using_token'] == self.CHAIN_INFO[params['chain']]['symbol']:

                balance = self.web3_connection.eth.get_balance(self.AGENT_WALLET['public_key'])
                if balance < price_quote['amount_in']:
                    raise ValueError(f"Insufficient ETH balance. Need {Web3.from_wei(price_quote['amount_in'], 'ether')} ETH")

                swap_tx = router.functions.swapExactETHForTokens(
                    amount_out_min,
                    [using_token_address, token_address],
                    self.AGENT_WALLET['public_key'],
                    deadline
                ).build_transaction({
                    'from': self.AGENT_WALLET['public_key'],
                    'value': price_quote['amount_in'],
                    'gas': 250000,
                    'gasPrice': self.get_gas_price(),
                    'nonce': self.web3_connection.eth.get_transaction_count(self.AGENT_WALLET['public_key']),
                    'chainId': self.web3_connection.eth.chain_id
                })

            else:
                token_contract = self.web3_connection.eth.contract(
                    address=using_token_address,
                    abi=TOKEN_ABI
                )
                
                balance = token_contract.functions.balanceOf(self.AGENT_WALLET['public_key']).call()
                if balance < price_quote['amount_in']:
                    raise ValueError(f"Insufficient {params['using_token']} balance")

                allowance = token_contract.functions.allowance(
                    self.AGENT_WALLET['public_key'],
                    router.address
                ).call()
                
                if allowance < price_quote['amount_in']:
                    approve_tx = token_contract.functions.approve(
                        router.address,
                        price_quote['amount_in']
                    ).build_transaction({
                        'from': self.AGENT_WALLET['public_key'],
                        'gas': 100000,
                        'gasPrice': self.get_gas_price(),
                        'nonce': self.web3_connection.eth.get_transaction_count(self.AGENT_WALLET['public_key']),
                        'chainId': self.web3_connection.eth.chain_id
                    })
                    
                    signed_tx = self.web3_connection.eth.account.sign_transaction(
                        approve_tx,
                        private_key=self.AGENT_WALLET['private_key']
                    )
                    tx_hash = self.web3_connection.eth.send_raw_transaction(signed_tx.raw_transaction)
                    self.web3_connection.eth.wait_for_transaction_receipt(tx_hash)

                swap_tx = router.functions.swapExactTokensForTokens(
                    price_quote['amount_in'],
                    amount_out_min,
                    [using_token_address, token_address],
                    self.AGENT_WALLET['public_key'],
                    deadline
                ).build_transaction({
                    'from': self.AGENT_WALLET['public_key'],
                    'gas': 250000,
                    'gasPrice': self.get_gas_price(),
                    'nonce': self.web3_connection.eth.get_transaction_count(self.AGENT_WALLET['public_key']),
                    'chainId': self.web3_connection.eth.chain_id
                })

            signed_tx = self.web3_connection.eth.account.sign_transaction(
                swap_tx,
                private_key=self.AGENT_WALLET['private_key']
            )
            tx_hash = self.web3_connection.eth.send_raw_transaction(signed_tx.raw_transaction)
            receipt = self.web3_connection.eth.wait_for_transaction_receipt(tx_hash)

            if receipt['status'] == 1:
                success_message = (
                    f"\nBought {price_quote['amount_out_formatted']} {params['token']} "
                    f"using {price_quote['amount_in_formatted']} {params['using_token']} "
                    f"at rate 1 {params['using_token']} = {1/price_quote['exchange_rate']:.8f} {params['token']} "
                    f"via UniswapV2 pool"
                )
                print(Fore.GREEN + success_message)
                print(f"View on explorer: {self.CHAIN_INFO[params['chain']]['explorer_url']}/tx/{self.web3_connection.to_hex(tx_hash)}")
            else:
                raise ValueError("Swap transaction failed!")

        except Exception as e:
            raise ValueError(f"Buy transaction failed: {str(e)}")

    def approve_token_spending(self, token_address, spender_address, amount):
        """Approve token spending for a specific contract"""
        try:
            token_contract = self.web3_connection.eth.contract(
                address=Web3.to_checksum_address(token_address),
                abi=TOKEN_ABI
            )

            current_allowance = token_contract.functions.allowance(
                self.AGENT_WALLET['public_key'],
                spender_address
            ).call()
            
            if current_allowance < amount:
                approve_tx = token_contract.functions.approve(
                    spender_address,
                    amount
                ).build_transaction({
                    'from': self.AGENT_WALLET['public_key'],
                    'gas': 100000,
                    'gasPrice': self.get_gas_price(),
                    'nonce': self.web3_connection.eth.get_transaction_count(self.AGENT_WALLET['public_key']),
                    'chainId': self.web3_connection.eth.chain_id
                })
                
                signed_approve = self.web3_connection.eth.account.sign_transaction(
                    approve_tx,
                    private_key=self.AGENT_WALLET['private_key']
                )
                
                tx_hash = self.web3_connection.eth.send_raw_transaction(signed_approve.rawTransaction)
                
                receipt = self.web3_connection.eth.wait_for_transaction_receipt(tx_hash)
                if receipt['status'] != 1:
                    raise ValueError("Token approval failed")
                
                print(Fore.GREEN + "Token approval successful")
                
        except Exception as e:
            raise ValueError(f"Failed to approve token spending: {str(e)}")

    def ensure_checksum_address(self, address):
        """Ensure an address is in checksum format"""
        try:
            if not address:
                raise ValueError("Empty address provided")
            return Web3.to_checksum_address(address.lower())
        except Exception as e:
            raise ValueError(f"Invalid address format: {address}")

    def get_coingecko_id(self, token_symbol, chain):
        """Map token symbols to CoinGecko IDs"""
        COINGECKO_IDS = {
            'ETH': 'ethereum',
            'DEGEN': 'degen',
            'USDC': 'usd-coin',
        }
        return COINGECKO_IDS.get(token_symbol.upper(), token_symbol.lower())

    def add_token_interactive(self):
        """Interactive token addition with validation and file update"""
        print(Fore.YELLOW + "\nAdding new token configuration:")
        
        try:
            token_name = input("Token name: ").strip().capitalize()
            chain_name = input("Chain name: ").strip().capitalize()
            
            if chain_name not in self.CHAIN_INFO:
                raise ValueError(f"Chain {chain_name} not supported!")

            contract_address = input("Contract address: ").strip()
            contract_address = Web3.to_checksum_address(contract_address)
            
            if token_name not in self.TOKENS:
                self.TOKENS[token_name] = {}
            self.TOKENS[token_name][chain_name] = contract_address

            current_file = os.path.abspath(__file__)
            with open(current_file, 'r', encoding='utf-8') as f:
                content = f.readlines()

            start_index = None
            end_index = None
            brace_count = 0
            in_tokens = False

            for i, line in enumerate(content):
                if line.strip().startswith('TOKENS = {'):
                    start_index = i
                    in_tokens = True
                    brace_count = 1
                    continue
                
                if in_tokens:
                    if '{' in line:
                        brace_count += 1
                    if '}' in line:
                        brace_count -= 1
                    if brace_count == 0:
                        end_index = i + 1
                        break

            if start_index is None or end_index is None:
                raise ValueError("TOKENS dictionary not found in file")

            has_entries = False
            for i in range(start_index + 1, end_index - 1):
                if "': {" in content[i]:
                    has_entries = True
                    break

            new_token_lines = []
            if has_entries:
                prev_line = content[end_index - 2].rstrip()
                if not prev_line.endswith(','):
                    content[end_index - 2] = prev_line + ',\n'
            
            new_token_lines.extend([
                f"    '{token_name}': {{\n",
                f"        '{chain_name}': '{contract_address}',\n",
                "    }"
            ])

            content.insert(end_index - 1, '\n'.join(new_token_lines) + '\n')

            with open(current_file, 'w', encoding='utf-8') as f:
                f.writelines(content)

            print(Fore.GREEN + f"\nToken {token_name} added successfully on {chain_name}!")

        except Exception as e:
            raise ValueError(f"Failed to add token: {str(e)}")

    def forget_token(self, token_name):
        """Remove token configuration"""
        try:
            # First normalize the input
            token_name = token_name.strip()
            
            # Find the actual token name with correct case
            actual_token = None
            for existing_token in self.TOKENS:
                if existing_token.upper() == token_name.upper():
                    actual_token = existing_token
                    break
                
            if not actual_token:
                raise ValueError(f"Token {token_name} not found")

            # Use the correct case for deletion and file search
            token_name = actual_token
            
            del self.TOKENS[token_name]

            current_file = os.path.abspath(__file__)
            with open(current_file, 'r', encoding='utf-8') as f:
                content = f.readlines()

            start_index = None
            end_index = None
            token_found = False
            brace_count = 0

            for i, line in enumerate(content):
                if f"'{token_name}'" in line and "': {" in line:
                    start_index = i
                    token_found = True
                    brace_count = 1
                    continue
                
                if token_found:
                    if '{' in line:
                        brace_count += 1
                    if '}' in line:
                        brace_count -= 1
                    if brace_count == 0:
                        end_index = i + 1
                        break

            if start_index is None or end_index is None:
                raise ValueError(f"Token {token_name} entry not found in file")

            is_last_entry = True
            for i in range(end_index, len(content)):
                if "': {" in content[i]:
                    is_last_entry = False
                    break

            if is_last_entry and start_index > 0:
                for i in range(start_index - 1, -1, -1):
                    if content[i].strip() == '},':
                        content[i] = content[i].replace('},', '}')
                        break

            del content[start_index:end_index]

            with open(current_file, 'w', encoding='utf-8') as f:
                f.writelines(content)

            print(Fore.GREEN + f"Token {token_name} removed successfully")

        except Exception as e:
            raise ValueError(f"Failed to remove token: {str(e)}")

    def add_chain_interactive(self):
        """Interactive chain addition with validation"""
        print(Fore.YELLOW + "\nAdding new chain configuration:")
        
        try:
            chain_name = input("Chain name: ").strip().capitalize()
            if chain_name in self.CHAIN_INFO:
                raise ValueError(f"Chain {chain_name} already exists!")

            chain_id = int(input("Chain ID: ").strip())
            rpc_url = input("RPC URL: ").strip()
            symbol = input("Native token symbol: ").strip().upper()
            explorer_url = input("Block explorer URL: ").strip()

            web3 = Web3(Web3.HTTPProvider(rpc_url))
            if not web3.is_connected():
                raise ValueError("Unable to connect to RPC URL")

            self.CHAIN_INFO[chain_name] = {
                'chain_id': chain_id,
                'rpc_url': rpc_url,
                'symbol': symbol,
                'decimals': 18,
                'explorer_url': explorer_url
            }

            current_file = os.path.abspath(__file__)
            with open(current_file, 'r', encoding='utf-8') as f:
                content = f.readlines()

            start_index = None
            end_index = None
            brace_count = 0
            in_chain_info = False

            for i, line in enumerate(content):
                if line.strip().startswith('CHAIN_INFO = {'):
                    start_index = i
                    in_chain_info = True
                    brace_count = 1
                    continue
                
                if in_chain_info:
                    if '{' in line:
                        brace_count += 1
                    if '}' in line:
                        brace_count -= 1
                    if brace_count == 0:
                        end_index = i + 1
                        break

            if start_index is None or end_index is None:
                raise ValueError("CHAIN_INFO dictionary not found in file")

            has_entries = False
            for i in range(start_index + 1, end_index - 1):
                if "': {" in content[i]:
                    has_entries = True
                    break

            new_chain_lines = []
            if has_entries:
                prev_line = content[end_index - 2].rstrip()
                if not prev_line.endswith(','):
                    content[end_index - 2] = prev_line + ',\n'
            
            new_chain_lines.extend([
                f"    '{chain_name}': {{",
                f"        'chain_id': {chain_id},",
                f"        'rpc_url': '{rpc_url}',",
                f"        'symbol': '{symbol}',",
                "        'decimals': 18,",
                f"        'explorer_url': '{explorer_url}'",
                "    }" 
            ])

            content.insert(end_index - 1, '\n'.join(new_chain_lines) + '\n')

            with open(current_file, 'w', encoding='utf-8') as f:
                f.writelines(content)

            print(Fore.GREEN + f"\nChain {chain_name} added successfully!")

        except Exception as e:
            raise ValueError(f"Failed to add chain: {str(e)}")

    def forget_chain(self, chain_name):
        """Remove chain configuration"""
        try:
            chain_name = chain_name.strip().capitalize()
            if chain_name not in self.CHAIN_INFO:
                raise ValueError(f"Chain {chain_name} not found")

            for token, chains in self.TOKENS.items():
                if chain_name in chains:
                    raise ValueError(f"Cannot remove chain {chain_name} as it is used by token {token}")

            del self.CHAIN_INFO[chain_name]

            self.save_chain_config()
            self._update_python_file_chain_removal(chain_name)

            print(Fore.GREEN + f"Chain {chain_name} removed successfully")

        except Exception as e:
            raise ValueError(f"Failed to remove chain: {str(e)}")

    def get_price(self, token_name, chain_name, amount, using_token=None):
        """Get price for token swap"""
        try:
            if not self.web3_connection or not self.web3_connection.is_connected():
                raise ConnectionError("No active web3 connection")

            if token_name not in self.TOKENS and token_name != self.CHAIN_INFO[chain_name]['symbol']:
                raise ValueError(f"Token {token_name} not supported")

            if using_token and using_token not in self.TOKENS and using_token != self.CHAIN_INFO[chain_name]['symbol']:
                raise ValueError(f"Token {using_token} not supported")

            token_address = None
            if token_name in self.TOKENS:
                if chain_name not in self.TOKENS[token_name]:
                    raise ValueError(f"Token {token_name} not supported on {chain_name}")
                token_address = self.TOKENS[token_name][chain_name]

            using_token_address = None
            if using_token in self.TOKENS:
                if chain_name not in self.TOKENS[using_token]:
                    raise ValueError(f"Token {using_token} not supported on {chain_name}")
                using_token_address = self.TOKENS[using_token][chain_name]

            path = []
            if token_address:
                path.append(token_address)
            if using_token_address:
                path.append(using_token_address)

            router_address = Web3.to_checksum_address("0x327Df1E6de05895d2ab08513aaDD9313Fe505d86")
            router_contract = self.web3_connection.eth.contract(
                address=router_address,
                abi=ROUTER_ABI
            )

            if path:
                amount_in_wei = self.web3_connection.to_wei(amount, 'ether')
                amounts = router_contract.functions.getAmountsOut(
                    amount_in_wei,
                    path
                ).call()
                return self.web3_connection.from_wei(amounts[-1], 'ether')
            
            return amount

        except Exception as e:
            raise ValueError(f"Failed to get price: {str(e)}")

    def handle_buy_command(self, command):
        """Handle the buy command"""
        global CHAIN_INFO, TOKENS
        try:
            params = self.parse_transaction_intent(command)
            if not params or params['action'] != 'buy':
                raise ValueError("Invalid buy command")

            token_name = params['token']
            chain_name = params['chain']
            amount = params['amount']
            using_token = params['using_token']

            if not all([token_name, chain_name, amount, using_token]):
                raise ValueError("Missing required parameters")

            if not self.connect_to_chain(chain_name):
                raise ConnectionError(f"Failed to connect to {chain_name}")

            price = self.get_price(token_name, chain_name, amount, using_token)
            print(f"Price quote: {price} {using_token}")

        except Exception as e:
            print(Fore.RED + f"Error: {str(e)}")

    def handle_sell_command(self, command):
        """Handle the sell command"""
        try:
            params = self.parse_transaction_intent(command)
            if not params or params['action'] != 'sell':
                raise ValueError("Invalid sell command")

        except Exception as e:
            print(Fore.RED + f"Error: {str(e)}")

    def _update_python_file_chain_removal(self, chain_name):
        """Remove chain entry from Python file"""
        try:
            current_file = os.path.abspath(__file__)
            with open(current_file, 'r', encoding='utf-8') as f:
                content = f.readlines()

            start_index = None
            end_index = None
            chain_found = False
            brace_count = 0

            for i, line in enumerate(content):
                if line.strip().startswith('CHAIN_INFO = {'):
                    start_index = i
                    continue
                
                if start_index is not None:
                    if f"'{chain_name}': {{" in line:
                        chain_start = i
                        chain_found = True
                        brace_count = 1
                        continue
                    
                    if chain_found:
                        if '{' in line:
                            brace_count += 1
                        if '}' in line:
                            brace_count -= 1
                        if brace_count == 0:
                            chain_end = i + 1
                            break

            if not chain_found:
                raise ValueError(f"Chain {chain_name} entry not found in file")

            is_last_entry = True
            for i in range(chain_end, len(content)):
                if "': {" in content[i]:
                    is_last_entry = False
                    break

            if is_last_entry and chain_start > 0:
                for i in range(chain_start - 1, -1, -1):
                    if content[i].strip() == '},':
                        content[i] = content[i].replace('},', '}')
                        break


            del content[chain_start:chain_end]

            with open(current_file, 'w', encoding='utf-8') as f:
                f.writelines(content)

        except Exception as e:
            raise ValueError(f"Failed to update Python file: {str(e)}")

    def analyze_contract(self, address: str, chain: str) -> None:
        """Analyze contract and display comprehensive report"""
        try:
            chain = chain.capitalize()
            if chain not in self.CHAIN_INFO:
                raise ValueError(f"Chain {chain} not supported")

            # Add this validation
            try:
                address = Web3.to_checksum_address(address)
            except Exception as e:
                print(Fore.RED + f"Invalid contract address format: {address}")
                return
            
            print(Fore.CYAN + "\n" + "═" * 80)
            print(Fore.GREEN + f"Analyzing contract: {address} on {chain}")
            print(Fore.CYAN + "═" * 80 + "\n")

            # Add error handling for contract data
            try:
                contract_data = self._get_contract_data(address, chain)
            except Exception as e:
                print(Fore.YELLOW + f"Note: Could not fetch basic contract data: {str(e)}")
                contract_data = None

            if contract_data:
                print(Fore.CYAN + "\nBASIC TOKEN INFO")
                print("═" * 50)
                
                basic_info = [
                    ['Token Name', contract_data.get('name', 'N/A')],
                    ['Token Symbol', contract_data.get('symbol', 'N/A')],
                    ['Contract Type', contract_data.get('contract_type', 'ERC20')],
                    ['Total Supply', contract_data.get('total_supply', 'N/A')],
                    ['Circulating Supply', contract_data.get('circulating_supply', 'N/A')],
                    ['Decimals', str(contract_data.get('decimals', 'N/A'))],
                    ['Website', contract_data.get('website', 'N/A')],
                    ['Contract Verified', '✅ Yes' if contract_data.get('is_verified') else '❌ No'],
                    ['Compiler', contract_data.get('compiler_version', 'N/A')],
                    ['Implementation', contract_data.get('implementation_address', 'N/A') if contract_data.get('is_proxy') else 'Not a proxy'],
                    ['Creation Date', contract_data.get('creation_date', 'N/A')],
                    ['Creation TX', contract_data.get('creation_tx', 'N/A')]
                ]
                print(create_table(basic_info, tablefmt='simple'))

            # Add error handling for DexScreener data
            try:
                dex_data = self._get_dexscreener_data(address)
                if dex_data:
                    self._display_market_metrics(dex_data)
                    self._display_trading_metrics(dex_data)
                    self._display_liquidity_info(dex_data)
            except Exception as e:
                print(Fore.YELLOW + f"Note: Could not fetch market data: {str(e)}")

            # Ask user if they want to see security and audit report
            proceed = input(Fore.YELLOW + "\nWould you like to see the security and audit report? (Y/N): ").lower()
            if proceed in ['y', 'yes']:
                print(Fore.CYAN + "\nFetching security and audit data...")
                
                try:
                    # Get security analysis from GoPlus
                    security_data = self._get_security_data(address, chain)
                    self._display_security_analysis(security_data)
                except Exception as e:
                    print(Fore.YELLOW + f"Warning: Error in security analysis: {str(e)}")
                    self._display_security_analysis(None)

                # Temporarily disable QuickIntel audit check due to API issues
                """
                try:
                    # Get audit info from QuickIntel
                    audit_data = self._get_audit_data(address, chain)
                    self._display_audit_info(audit_data)
                except Exception as e:
                    print(Fore.YELLOW + f"Warning: Error in audit analysis: {str(e)}")
                    self._display_audit_info(None)
                """
                # Display placeholder for audit info
                print(Fore.CYAN + "\nAUDIT INFORMATION")
                print("═" * 50)
                print("Audit check temporarily disabled")

        except Exception as e:
            print(Fore.RED + f"Error analyzing contract: {str(e)}")

    def _get_dexscreener_data(self, address: str) -> Optional[Dict]:
        """Fetch token data from DexScreener API"""
        try:
            url = f"https://api.dexscreener.com/latest/dex/tokens/{address}"
            response = requests.get(url)
            if response.status_code == 200:
                data = response.json()
                if data.get('pairs'):
                    return data['pairs'][0]
            return None
        except Exception as e:
            print(Fore.YELLOW + f"Warning: Could not fetch DEX data: {str(e)}")
            return None

    def _get_contract_data(self, address: str, chain: str = None) -> Optional[Dict]:
        """Fetch comprehensive contract data from blockchain explorer"""
        try:
            # If chain specified, try that first
            if chain and chain in self.CHAIN_INFO:
                chain_info = self.CHAIN_INFO[chain]
                api_url = chain_info.get('explorer_api')
                api_key = chain_info.get('explorer_api_key')
                explorer_url = chain_info.get('explorer_url')
                rpc_url = chain_info.get('rpc_url')
                
                if api_url and api_key and rpc_url:
                    try:
                        # Get contract source code and verification status
                        params = {
                            'module': 'contract',
                            'action': 'getsourcecode',
                            'address': address,
                            'apikey': api_key
                        }
                        
                        response = requests.get(api_url, params=params)
                        contract_info = response.json()['result'][0] if response.status_code == 200 and response.json()['status'] == '1' else {}

                        # Get contract creation info
                        txn_params = {
                            'module': 'account',
                            'action': 'txlist',
                            'address': address,
                            'startblock': '0',
                            'endblock': '99999999',
                            'page': '1',
                            'offset': '1',
                            'sort': 'asc',
                            'apikey': api_key
                        }
                        
                        txn_response = requests.get(api_url, params=txn_params)
                        txn_data = txn_response.json()
                        creation_tx = None
                        creation_date = None
                        if txn_data.get('status') == '1' and txn_data.get('result'):
                            first_tx = txn_data['result'][0]
                            creation_tx = first_tx['hash']
                            creation_date = datetime.fromtimestamp(int(first_tx['timeStamp'])).strftime('%Y-%m-%d')

                        # Get token info directly from contract
                        web3 = Web3(Web3.HTTPProvider(rpc_url))
                        
                        # Try to get ABI, fallback to basic ERC20 ABI if not available
                        contract_abi = None
                        try:
                            if contract_info.get('ABI') and contract_info['ABI'] != 'Contract source code not verified':
                                contract_abi = json.loads(contract_info['ABI'])
                        except:
                            pass
                        
                        if not contract_abi:
                            contract_abi = TOKEN_ABI  # Fallback to basic ERC20 ABI

                        try:
                            contract = web3.eth.contract(
                                address=Web3.to_checksum_address(address),
                                abi=contract_abi
                            )

                            # Try to get basic token info
                            try:
                                name = contract.functions.name().call()
                                symbol = contract.functions.symbol().call()
                                decimals = contract.functions.decimals().call()
                                
                                # Get raw numbers first
                                total_supply_raw = contract.functions.totalSupply().call()
                                total_supply_number = total_supply_raw / (10 ** decimals)
                                
                                # Calculate circulating supply
                                excluded_addresses = [
                                    '0x000000000000000000000000000000000000dead',
                                    '0x0000000000000000000000000000000000000000'
                                ]
                                circulating_supply_number = total_supply_number
                                for excluded in excluded_addresses:
                                    try:
                                        balance = contract.functions.balanceOf(Web3.to_checksum_address(excluded)).call() / (10 ** decimals)
                                        circulating_supply_number -= balance
                                    except:
                                        continue

                                # Format numbers AFTER all calculations are done
                                total_supply_formatted = f"{self._format_number(total_supply_number)} {symbol}"
                                circulating_supply_formatted = f"{self._format_number(circulating_supply_number)} {symbol}"

                                return {
                                    'name': name,
                                    'symbol': symbol,
                                    'contract_type': 'ERC20',
                                    'total_supply': total_supply_formatted,
                                    'circulating_supply': circulating_supply_formatted,
                                    'decimals': decimals,
                                    'website': contract_info.get('Website', 'N/A'),
                                    'is_verified': bool(int(contract_info.get('IsVerified', '0'))),
                                    'compiler_version': contract_info.get('CompilerVersion', 'N/A'),
                                    'is_proxy': bool(contract_info.get('Proxy', '0') == '1'),
                                    'implementation_address': contract_info.get('Implementation', 'N/A'),
                                    'creation_date': creation_date or 'N/A',
                                    'creation_tx': f"{creation_tx}\n{explorer_url}/tx/{creation_tx}" if creation_tx else 'N/A'
                                }
                            except Exception as e:
                                #print(Fore.YELLOW + f"Note: Could not read token info: {str(e)}")
                                pass

                        except Exception as contract_e:
                            print(Fore.YELLOW + f"Note: Contract interaction failed: {str(contract_e)}")

                    except Exception as chain_e:
                        print(Fore.YELLOW + f"Note: Chain {chain} check failed: {str(chain_e)}")

            # Try to get chain info for all supported chains (fallback)
            for chain_name, chain_info in self.CHAIN_INFO.items():
                if chain and chain_name == chain:  # Skip if we already tried this chain
                    continue
                    
                api_url = chain_info.get('explorer_api')
                api_key = chain_info.get('explorer_api_key')
                explorer_url = chain_info.get('explorer_url')
                rpc_url = chain_info.get('rpc_url')
                
                if not api_url or not api_key or not rpc_url:
                    continue

                # Get contract source code and verification status
                params = {
                    'module': 'contract',
                    'action': 'getsourcecode',
                    'address': address,
                    'apikey': api_key
                }
                
                try:
                    response = requests.get(api_url, params=params)
                    contract_info = response.json()['result'][0] if response.status_code == 200 and response.json()['status'] == '1' else {}

                    # Get contract creation info
                    txn_params = {
                        'module': 'account',
                        'action': 'txlist',
                        'address': address,
                        'startblock': '0',
                        'endblock': '99999999',
                        'page': '1',
                        'offset': '1',
                        'sort': 'asc',
                        'apikey': api_key
                    }
                    
                    txn_response = requests.get(api_url, params=txn_params)
                    txn_data = txn_response.json()
                    creation_tx = None
                    creation_date = None
                    if txn_data.get('status') == '1' and txn_data.get('result'):
                        first_tx = txn_data['result'][0]
                        creation_tx = first_tx['hash']
                        creation_date = datetime.fromtimestamp(int(first_tx['timeStamp'])).strftime('%Y-%m-%d')

                    # Get token info directly from contract
                    web3 = Web3(Web3.HTTPProvider(rpc_url))
                    
                    # Try to get ABI, fallback to basic ERC20 ABI if not available
                    contract_abi = None
                    try:
                        if contract_info.get('ABI') and contract_info['ABI'] != 'Contract source code not verified':
                            contract_abi = json.loads(contract_info['ABI'])
                    except:
                        pass
                    
                    if not contract_abi:
                        contract_abi = TOKEN_ABI  # Fallback to basic ERC20 ABI

                    try:
                        contract = web3.eth.contract(
                            address=Web3.to_checksum_address(address),
                            abi=contract_abi
                        )

                        # Try to get basic token info
                        try:
                            name = contract.functions.name().call()
                            symbol = contract.functions.symbol().call()
                            decimals = contract.functions.decimals().call()
                            
                            # Get raw numbers first
                            total_supply_raw = contract.functions.totalSupply().call()
                            total_supply_number = total_supply_raw / (10 ** decimals)
                            
                            # Calculate circulating supply
                            excluded_addresses = [
                                '0x000000000000000000000000000000000000dead',
                                '0x0000000000000000000000000000000000000000'
                            ]
                            circulating_supply_number = total_supply_number
                            for excluded in excluded_addresses:
                                try:
                                    balance = contract.functions.balanceOf(Web3.to_checksum_address(excluded)).call() / (10 ** decimals)
                                    circulating_supply_number -= balance
                                except:
                                    continue

                            # Format numbers AFTER all calculations are done
                            total_supply_formatted = f"{self._format_number(total_supply_number)} {symbol}"
                            circulating_supply_formatted = f"{self._format_number(circulating_supply_number)} {symbol}"

                            return {
                                'name': name,
                                'symbol': symbol,
                                'contract_type': 'ERC20',
                                'total_supply': total_supply_formatted,
                                'circulating_supply': circulating_supply_formatted,
                                'decimals': decimals,
                                'website': contract_info.get('Website', 'N/A'),
                                'is_verified': bool(int(contract_info.get('IsVerified', '0'))),
                                'compiler_version': contract_info.get('CompilerVersion', 'N/A'),
                                'is_proxy': bool(contract_info.get('Proxy', '0') == '1'),
                                'implementation_address': contract_info.get('Implementation', 'N/A'),
                                'creation_date': creation_date or 'N/A',
                                'creation_tx': f"{creation_tx}\n{explorer_url}/tx/{creation_tx}" if creation_tx else 'N/A'
                            }
                        except Exception as e:
                            # If we can't get token info, this might not be an ERC20 contract
                            #print(Fore.YELLOW + f"Note: Could not read token info: {str(e)}")
                            # Add continue here to try fallback
                            continue

                    except Exception as contract_e:
                        print(Fore.YELLOW + f"Note: Contract interaction failed: {str(contract_e)}")
                        # Add continue here to try fallback
                        continue

                except Exception as chain_e:
                    print(Fore.YELLOW + f"Note: Chain {chain_name} check failed: {str(chain_e)}")
                    # Add continue here to try fallback
                    continue

            # If we get here, we couldn't get data from any chain
            #print(Fore.YELLOW + "Warning: Could not fetch contract data from any chain")
            return None

        except Exception as e:
            print(Fore.RED + f"Error analyzing contract: {str(e)}")
            return None

    def _get_security_data(self, address: str, chain: str) -> Optional[Dict]:
        """Get security analysis from GoPlus"""
        try:
            chain_id = str(self.CHAIN_INFO[chain]['chain_id'])
            token = Token(access_token=None)
            
            # Add timeout handling
            try:
                response = token.token_security(
                    chain_id=chain_id,
                    addresses=[address],
                    **{"_request_timeout": 10}
                )
            except Exception as e:
                print(Fore.YELLOW + f"Warning: Security API request failed: {str(e)}")
                return None

            if hasattr(response, 'result'):
                raw_data = response.result
                address_lower = address.lower()
                
                if isinstance(raw_data, dict) and address_lower in raw_data:
                    data = raw_data[address_lower]
                elif isinstance(raw_data, list) and raw_data:
                    data = raw_data[0]
                else:
                    return None

                # Add safe conversion for decimals and total supply
                try:
                    decimals = int(data.decimals if hasattr(data, 'decimals') else 18)
                except (ValueError, TypeError):
                    decimals = 18

                try:
                    total_supply = float(data.total_supply) / (10 ** decimals) if hasattr(data, 'total_supply') and data.total_supply is not None else 0
                except (ValueError, TypeError):
                    total_supply = 0

                # Add safe conversion for numeric values
                def safe_float(value):
                    try:
                        return float(value) if value is not None else 0.0
                    except (ValueError, TypeError):
                        return 0.0

                def safe_int(value):
                    try:
                        return int(value) if value is not None else 0
                    except (ValueError, TypeError):
                        return 0

                # Update security data with safe conversions
                security_data = {
                    'ownership_renounced': bool(data.owner_address == '0x0000000000000000000000000000000000000000' if hasattr(data, 'owner_address') else False),
                    'buy_tax': safe_float(data.buy_tax if hasattr(data, 'buy_tax') else 0),
                    'sell_tax': safe_float(data.sell_tax if hasattr(data, 'sell_tax') else 0),
                    'tax_modifiable': bool(data.tax_modifiable if hasattr(data, 'tax_modifiable') else False),
                    'external_call': bool(data.external_call if hasattr(data, 'external_call') else False),
                    'hidden_owner': bool(data.hidden_owner if hasattr(data, 'hidden_owner') else False),
                    'open_source': bool(data.is_open_source if hasattr(data, 'is_open_source') else False),
                    'is_honeypot': bool(data.is_honeypot if hasattr(data, 'is_honeypot') else False),
                    'is_proxy': bool(data.is_proxy if hasattr(data, 'is_proxy') else False),
                    'is_mintable': bool(data.is_mintable if hasattr(data, 'is_mintable') else False),
                    'transfer_pausable': bool(data.transfer_pausable if hasattr(data, 'transfer_pausable') else False),
                    'trading_cooldown': bool(data.trading_cooldown if hasattr(data, 'trading_cooldown') else False),
                    'cannot_sell_all': bool(data.cannot_sell_all if hasattr(data, 'cannot_sell_all') else False),
                    'owner_change_balance': bool(data.owner_change_balance if hasattr(data, 'owner_change_balance') else False),
                    'is_blacklisted': bool(data.is_blacklisted if hasattr(data, 'is_blacklisted') else False),
                    'is_whitelisted': bool(data.is_whitelisted if hasattr(data, 'is_whitelisted') else False),
                    'is_anti_whale': bool(data.is_anti_whale if hasattr(data, 'is_anti_whale') else False),
                    'holder_count': safe_int(data.holder_count if hasattr(data, 'holder_count') else 0),
                    'lp_holder_count': safe_int(data.lp_holder_count if hasattr(data, 'lp_holder_count') else 0),
                    'creator_address': data.creator_address if hasattr(data, 'creator_address') else None,
                    'creator_balance': safe_float(data.creator_balance) / (10 ** decimals) if hasattr(data, 'creator_balance') else 0,
                    'owner_address': data.owner_address if hasattr(data, 'owner_address') else None,
                    'owner_balance': safe_float(data.owner_balance) / (10 ** decimals) if hasattr(data, 'owner_balance') else 0,
                    'total_supply': total_supply,
                    'decimals': decimals,
                    'chain': chain
                }
                
                return security_data

            return None

        except Exception as e:
            print(Fore.YELLOW + f"Warning: Could not fetch security data: {str(e)}")
            return None

    def _get_contract_creator_data(self, address: str, chain: str) -> Optional[Dict]:
        """Get contract creator data from block explorer APIs"""
        try:
            chain_data = self.CHAIN_INFO.get(chain)
            if not chain_data:
                return None

            api_url = chain_data['explorer_api']
            api_key = chain_data['explorer_api_key']

            if not api_key:
                print(Fore.YELLOW + f"Warning: No API key found for {chain} explorer")
                return None

            # Get contract creator
            params = {
                'module': 'contract',
                'action': 'getcontractcreator',
                'contractaddresses': address,
                'apikey': api_key
            }
            
            response = requests.get(api_url, params=params)
            if response.status_code == 200:
                data = response.json()
                if data['status'] == '1' and data['result']:
                    creator = data['result'][0]['contractCreator']
                    
                    # Get creator balance
                    balance_params = {
                        'module': 'account',
                        'action': 'tokenbalance',
                        'contractaddress': address,
                        'address': creator,
                        'tag': 'latest',
                        'apikey': api_key
                    }
                    
                    balance_response = requests.get(api_url, params=balance_params)
                    if balance_response.status_code == 200:
                        balance_data = balance_response.json()
                        if balance_data['status'] == '1':
                            balance = int(balance_data['result']) / (10 ** 18)
                            return {
                                'creator_address': creator,
                                'creator_balance': balance
                            }
                    
                    return {
                        'creator_address': creator
                    }
            return None
        except Exception as e:
            print(Fore.YELLOW + f"Warning: Could not fetch {chain} explorer data: {str(e)}")
            return None

    def _get_audit_data(self, address: str, chain: str) -> Optional[Dict]:
        """Get audit information from QuickIntel API"""
        try:
            url = "https://api.quickintel.io/free/v1/audits"
            
            # Map chain names to what QuickIntel expects
            chain_mapping = {
                'Base': 'base',
                'Ethereum': 'ethereum',
                'BSC': 'bsc',
                'Polygon': 'polygon',
                'base': 'base',
                'ethereum': 'ethereum',
                'bsc': 'bsc',
                'polygon': 'polygon'
            }
            
            chain_name = chain_mapping.get(chain, chain.lower())
            
            params = {
                "address": address.lower(),
                "chain": chain_name
            }
            
            headers = {
                "accept": "application/json",
                "user-agent": "Mozilla/5.0"
            }
            
            response = requests.get(url, params=params, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, dict):
                    if data.get('success'):
                        return data.get('data')
                    else:
                        print(Fore.YELLOW + f"Warning: API returned error: {data.get('message', 'Unknown error')}")
                return None
            elif response.status_code == 429:
                print(Fore.YELLOW + "Warning: Rate limit exceeded for audit API")
                return None
            else:
                print(Fore.YELLOW + f"Warning: Audit API returned status code {response.status_code}")
                return None
                
        except requests.Timeout:
            print(Fore.YELLOW + "Warning: Audit API request timed out")
            return None
        except requests.RequestException as e:
            print(Fore.YELLOW + f"Warning: Could not fetch audit data: {str(e)}")
            return None
        except Exception as e:
            print(Fore.YELLOW + f"Warning: Unexpected error fetching audit data: {str(e)}")
            return None

    def _display_market_metrics(self, data: Dict) -> None:
        """Display market metrics in a formatted table"""
        print(Fore.CYAN + "\nMARKET METRICS")
        print("═" * 50)
        
        metrics = [
            ['Price USD', f"${data.get('priceUsd', 'N/A')}"],
            ['Price ETH', f"{data.get('priceNative', 'N/A')} ETH"],
            ['Market Cap', f"${self._format_number(data.get('marketCap', 'N/A'))}"],
            ['FDV', f"${self._format_number(data.get('fdv', 'N/A'))}"],
            ['Liquidity', f"${self._format_number(data.get('liquidity', {}).get('usd', 'N/A'))}"]
        ]
        
        print(create_table(metrics, tablefmt='simple'))

    def _display_trading_metrics(self, data: Dict) -> None:
        """Display trading metrics and price changes"""
        print(Fore.CYAN + "\nTRADING METRICS")
        print("═" * 50)
        
        price_changes = [
            ['5m', f"{data.get('priceChange', {}).get('m5', 'N/A')}%"],
            ['1h', f"{data.get('priceChange', {}).get('h1', 'N/A')}%"],
            ['6h', f"{data.get('priceChange', {}).get('h6', 'N/A')}%"],
            ['24h', f"{data.get('priceChange', {}).get('h24', 'N/A')}%"]
        ]
        
        # Get transaction data
        txns_24h = data.get('txns', {}).get('h24', {})
        buys = txns_24h.get('buys', 0)
        sells = txns_24h.get('sells', 0)
        total_txns = buys + sells
        
        volume_data = [
            ['Transactions', str(total_txns)],
            ['Volume 24h', f"${self._format_number(data.get('volume', {}).get('h24', 'N/A'))}"],
            ['Buys 24h', str(buys)],
            ['Sells 24h', str(sells)]
        ]
        
        print(create_table(price_changes, headers=['Period', 'Change'], tablefmt='simple'))
        print("\n" + create_table(volume_data, tablefmt='simple'))

    def _display_liquidity_info(self, data: Dict) -> None:
        """Display liquidity pool information"""
        print(Fore.CYAN + "\nLIQUIDITY INFO")
        print("═" * 50)
        
        # Convert timestamp to human-readable format
        try:
            timestamp = int(data.get('pairCreatedAt', 0)) / 1000
            created_date = datetime.fromtimestamp(timestamp)
            days_ago = (datetime.now() - created_date).days
            if days_ago > 30:
                months_ago = days_ago // 30
                time_ago = f"{months_ago} months ago" if months_ago > 1 else "1 month ago"
            else:
                time_ago = f"{days_ago} days ago" if days_ago > 1 else "1 day ago"
            created_str = f"{created_date.strftime('%Y-%m-%d')} ({time_ago})"
        except:
            created_str = 'N/A'
        
        pool_info = [
            ['Pair Address', data.get('pairAddress', 'N/A')],
            ['DEX', data.get('dexId', 'N/A').capitalize()],
            ['Pair Created', created_str],
            ['Base Token', f"{data.get('baseToken', {}).get('symbol', 'N/A')} ({data.get('baseToken', {}).get('address', 'N/A')})"],
            ['Quote Token', f"{data.get('quoteToken', {}).get('symbol', 'N/A')} ({data.get('quoteToken', {}).get('address', 'N/A')})"]
        ]
        
        print(create_table(pool_info, tablefmt='simple'))

    def _display_security_analysis(self, data: Dict) -> None:
        """Display security analysis from GoPlus"""
        print(Fore.CYAN + "\nSECURITY ANALYSIS")
        print("═" * 50)
        
        try:
            def format_address_with_link(addr, chain):
                if not addr or addr == 'N/A':
                    return 'N/A'
                chain_data = self.CHAIN_INFO.get(chain)
                if chain_data:
                    explorer_url = chain_data['explorer_url']
                    return f"{addr}\n{explorer_url}/address/{addr}"
                return addr

            def format_balance_with_percentage(balance, total_supply):
                if not balance or balance == 'N/A' or not total_supply:
                    return 'N/A'
                try:
                    balance_float = float(balance)
                    percentage = (balance_float / float(total_supply)) * 100
                    return f"{self._format_number(balance_float)} ({percentage:.3f}%)"
                except:
                    return str(balance)

            if not data:
                print("No security data available")
                return

            # Contract Security
            contract_flags = [
                ['Open Source', '✅ Yes' if data.get('is_open_source') else '🚨 No'],
                ['Proxy Contract', '⚠️ Yes' if data.get('is_proxy') else '✅ No'],
                ['Mint Function', '⚠️ Yes' if data.get('is_mintable') else '✅ No'],
                ['Hidden Owner', '🚨 Yes' if data.get('hidden_owner') else '✅ No'],
                ['Can Take Back Ownership', '🚨 Yes' if data.get('can_take_back_ownership') else '✅ No'],
                ['Owner Can Change Balance', '🚨 Yes' if data.get('owner_change_balance') else '✅ No'],
                ['With External Call', '⚠️ Yes' if data.get('external_call') else '✅ No'],
                ['Gas Abuse', '🚨 Yes' if data.get('gas_abuse') else '✅ No'],
                ['Self Destruct', '🚨 Yes' if data.get('selfdestruct') else '✅ No']
            ]

            # Trading Security
            trading_flags = [
                ['Buy Tax', f"✅ 0.0%" if data.get('buy_tax', 0) == 0 else f"⚠️ {data.get('buy_tax')}%"],
                ['Sell Tax', f"✅ 0.0%" if data.get('sell_tax', 0) == 0 else f"⚠️ {data.get('sell_tax')}%"],
                ['Cannot Buy', '🚨 Yes' if data.get('cannot_buy') else '✅ No'],
                ['Cannot Sell All', '🚨 Yes' if data.get('cannot_sell_all') else '✅ No'],
                ['Tax Modifiable', '⚠️ Yes' if data.get('slippage_modifiable') else '✅ No'],
                ['Is Honeypot', '🚨 Yes' if data.get('is_honeypot') else '✅ No'],
                ['Transfer Pausable', '⚠️ Yes' if data.get('transfer_pausable') else '✅ No'],
                ['Has Blacklist', '⚠️ Yes' if data.get('is_blacklisted') else '✅ No'],
                ['Has Whitelist', '⚠️ Yes' if data.get('is_whitelisted') else '✅ No'],
                ['Trading Cooldown', '⚠️ Yes' if data.get('trading_cooldown') else '✅ No'],
                ['Personal Slippage Modifiable', '⚠️ Yes' if data.get('personal_slippage_modifiable') else '✅ No'],
                ['Is Anti Whale', '⚠️ Yes' if data.get('is_anti_whale') else '✅ No']
            ]

            # Info Security
            info_flags = [
                ['Holder Count', f"{data.get('holder_count', 0):,}"],
                ['LP Holder Count', str(data.get('lp_holder_count', 'N/A'))],
                ['Creator Address', format_address_with_link(data.get('creator_address'), data.get('chain'))],
                ['Creator Balance', format_balance_with_percentage(data.get('creator_balance'), data.get('total_supply'))],
                ['Owner Address', format_address_with_link(data.get('owner_address'), data.get('chain'))],
                ['Owner Balance', format_balance_with_percentage(data.get('owner_balance'), data.get('total_supply'))],
            ]

            print("\nCONTRACT SECURITY")
            print("═" * 30)
            print(create_table(contract_flags, tablefmt='simple'))

            print("\nTRADING SECURITY")
            print("═" * 30)
            print(create_table(trading_flags, tablefmt='simple'))

            print("\nINFO SECURITY")
            print("═" * 30)
            print(create_table(info_flags, tablefmt='simple'))

            # Calculate risk assessment
            critical_issues = [
                data.get('is_honeypot'),
                data.get('hidden_owner'),
                data.get('owner_change_balance'),
                data.get('cannot_sell_all'),
                not data.get('is_open_source'),
                data.get('gas_abuse'),
                data.get('selfdestruct'),
                data.get('is_airdrop_scam') == '1',
                data.get('is_true_token') == '0'
            ]

            warnings = [
                data.get('is_proxy'),
                data.get('is_mintable'),
                data.get('external_call'),
                data.get('slippage_modifiable'),
                data.get('transfer_pausable'),
                data.get('is_blacklisted'),
                data.get('is_whitelisted'),
                data.get('trading_cooldown'),
                data.get('personal_slippage_modifiable'),
                data.get('is_anti_whale'),
                float(data.get('buy_tax', 0)) > 0,
                float(data.get('sell_tax', 0)) > 0
            ]

            critical_count = sum(1 for x in critical_issues if x)
            warning_count = sum(1 for x in warnings if x)

            # Display any additional risks or notes
            if data.get('other_potential_risks'):
                print(Fore.YELLOW + "\nOTHER POTENTIAL RISKS")
                print("═" * 30)
                print(data.get('other_potential_risks'))

            if data.get('note'):
                print(Fore.YELLOW + "\nNOTES")
                print("═" * 30)
                print(data.get('note'))

            print("\nRISK ASSESSMENT")
            print("═" * 30)
            if critical_count > 0:
                print(Fore.RED + f"🚨 HIGH RISK - Found {critical_count} critical issues and {warning_count} warnings")
            elif warning_count > 0:
                print(Fore.YELLOW + f"⚠️ MEDIUM RISK - Found {warning_count} warnings")
            else:
                print(Fore.GREEN + "✅ LOW RISK - No issues found")

        except Exception as e:
            print(Fore.YELLOW + f"Warning: Error displaying security data: {str(e)}")

    def _display_audit_info(self, data: Dict) -> None:
        """Display audit information"""
        print(Fore.CYAN + "\nAUDIT INFORMATION")
        print("═" * 50)
        
        try:
            if data and isinstance(data, dict) and data.get('audits'):
                audit_info = []
                for audit in data['audits']:
                    # Add more detailed audit information
                    status = audit.get('status', 'N/A')
                    status_colored = (
                        Fore.GREEN + status if status.lower() == 'passed' 
                        else Fore.RED + status if status.lower() == 'failed'
                        else Fore.YELLOW + status
                    )
                    
                    audit_info.append([
                        audit.get('auditor', 'N/A'),
                        audit.get('date', 'N/A'),
                        status_colored + Style.RESET_ALL, 
                        audit.get('report_url', 'N/A')
                    ])
                
                headers = ['Auditor', 'Date', 'Status', 'Report']
                print(create_table(audit_info, headers=headers, tablefmt='simple'))
                
                if audit_info:
                    print(Fore.GREEN + f"\nFound {len(audit_info)} audit(s) for this contract")
                else:
                    print(Fore.YELLOW + "\nNo audit details available in the response")
            else:
                audit_info = [['N/A', 'N/A', 'N/A', 'N/A']]
                headers = ['Auditor', 'Date', 'Status', 'Report']
                print(create_table(audit_info, headers=headers, tablefmt='simple'))
                print(Fore.YELLOW + "No audits found for this contract")
                
        except Exception as e:
            print(Fore.YELLOW + f"Warning: Error displaying audit data: {str(e)}")
            audit_info = [['N/A', 'N/A', 'N/A', 'N/A']]
            headers = ['Auditor', 'Date', 'Status', 'Report']
            print(create_table(audit_info, headers=headers, tablefmt='simple'))

    def _format_number(self, num):
        """Format large numbers with B/M/K suffixes"""
        try:
            num = float(num)
            if num >= 1_000_000_000:
                return f"{num/1_000_000_000:.1f}B"
            elif num >= 1_000_000:
                return f"{num/1_000_000:.1f}M"
            elif num >= 1_000:
                return f"{num/1_000:.1f}K"
            else:
                return f"{num:.2f}"
        except (ValueError, TypeError):
            return str(num)

    def monitor_token(self, token_address: str, chain: str, metrics: list = None) -> Dict:
        """Monitor specific token metrics and store in database"""
        if not metrics:
            metrics = ['reserves', 'volume', 'fees']
        
        try:
            if not self.connect_to_chain(chain):
                raise ValueError(f"Failed to connect to {chain}")
                
            data = {
                'address': token_address,
                'chain': chain,
                'timestamp': int(time.time()),
                'metrics': {}
            }

            # Get DEXScreener data (like analyze does)
            dex_data = self._get_dexscreener_data(token_address)
            if dex_data:
                if 'reserves' in metrics:
                    data['metrics']['reserves'] = {
                        'token': float(dex_data.get('liquidity', {}).get('usd', 0)),
                        'eth': float(dex_data.get('liquidity', {}).get('base', 0)),
                        'last_updated': int(time.time())
                    }
                
                if 'volume' in metrics:
                    data['metrics']['volume'] = {
                        '24h': float(dex_data.get('volume', {}).get('h24', 0)),
                        'txns': {
                            'buys': int(dex_data.get('txns', {}).get('h24', {}).get('buys', 0)),
                            'sells': int(dex_data.get('txns', {}).get('h24', {}).get('sells', 0))
                        }
                    }
            
            if 'fees' in metrics:
                # Get token tax info from security data
                security_data = self._get_security_data(token_address, chain)
                if security_data:
                    data['metrics']['fees'] = {
                        'buy_tax': float(security_data.get('buy_tax', 0)),
                        'sell_tax': float(security_data.get('sell_tax', 0))
                    }
            
            # Store in database if configured
            try:
                if hasattr(self, 'db_config') and data['metrics']:
                    self.store_monitoring_data(data)
            except Exception as db_error:
                print(Fore.YELLOW + f"Warning: Could not store monitoring data: {str(db_error)}")
            
            return data

        except Exception as e:
            print(Fore.RED + f"Error monitoring token: {str(e)}")
            return None

    def _display_monitoring_data(self, data: Dict) -> None:
        """Display token monitoring data in a formatted table"""
        print(Fore.CYAN + "\nTOKEN MONITORING DATA")
        print("═" * 50)
        
        # Basic info
        basic_info = [
            ['Contract', data['address']],
            ['Chain', data['chain']],
            ['Timestamp', datetime.fromtimestamp(data['timestamp']).strftime('%Y-%m-%d %H:%M:%S')]
        ]
        print(create_table(basic_info, tablefmt='simple'))
        
        # Display reserves if available
        if 'reserves' in data['metrics']:
            reserves = data['metrics']['reserves']
            print(Fore.CYAN + "\nLIQUIDITY RESERVES")
            print("═" * 30)
            
            reserves_data = [
                ['Token Reserve', f"${self._format_number(reserves['token'])}"],
                ['ETH Reserve', f"{self._format_number(reserves['eth'])} ETH"],
                ['Last Updated', datetime.fromtimestamp(reserves['last_updated']).strftime('%H:%M:%S')]
            ]
            print(create_table(reserves_data, tablefmt='simple'))
        
        # Display volume if available
        if 'volume' in data['metrics']:
            volume = data['metrics']['volume']
            print(Fore.CYAN + "\n24H TRADING ACTIVITY")
            print("═" * 30)
            
            txns = volume.get('txns', {})
            volume_data = [
                ['24h Volume', f"${self._format_number(volume['24h'])}"],
                ['Buy Transactions', txns.get('buys', 'N/A')],
                ['Sell Transactions', txns.get('sells', 'N/A')],
                ['Total Transactions', txns.get('buys', 0) + txns.get('sells', 0)]
            ]
            print(create_table(volume_data, tablefmt='simple'))
        
        # Display fees if available
        if 'fees' in data['metrics']:
            fees = data['metrics']['fees']
            print(Fore.CYAN + "\nTOKEN FEES")
            print("═" * 30)
            
            fees_data = [
                ['Buy Tax', f"{fees['buy_tax']}%"],
                ['Sell Tax', f"{fees['sell_tax']}%"]
            ]
            print(create_table(fees_data, tablefmt='simple'))
        
        # Display alerts if any metrics are concerning
        alerts = []
        if 'volume' in data['metrics']:
            if data['metrics']['volume']['24h'] == 0:
                alerts.append("⚠️ No trading volume in last 24 hours")
        
        if 'fees' in data['metrics']:
            fees = data['metrics']['fees']
            if fees['buy_tax'] > 10:
                alerts.append(f"🚨 High buy tax: {fees['buy_tax']}%")
            if fees['sell_tax'] > 10:
                alerts.append(f"🚨 High sell tax: {fees['sell_tax']}%")
        
        if alerts:
            print(Fore.YELLOW + "\nALERTS")
            print("═" * 30)
            for alert in alerts:
                print(alert)

    def _init_database(self) -> None:
        """Initialize database connection and verify tables exist"""
        try:
            with self._get_db_connection() as conn:
                cur = conn.cursor()
                
                # Verify the table exists
                cur.execute("""
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables 
                        WHERE table_schema = 'public' 
                        AND table_name = 'token_metrics'
                    );
                """)
                
                if not cur.fetchone()[0]:
                    print(Fore.RED + "Error: Required database table 'token_metrics' does not exist.")
                    print("Please run the database setup SQL commands first.")
                    raise ValueError("Database not properly initialized")
                
                # Verify indexes exist
                cur.execute("""
                    SELECT COUNT(*) FROM pg_indexes 
                    WHERE tablename = 'token_metrics' 
                    AND schemaname = 'public';
                """)
                
                if cur.fetchone()[0] < 3:  # We expect 3 indexes
                    print(Fore.YELLOW + "Warning: Some indexes are missing. Query performance might be affected.")
                    
            print(Fore.GREEN + "Database connection successful")
                    
        except Exception as e:
            print(Fore.RED + f"Database initialization error: {str(e)}")
            print("Please ensure the database is properly set up and credentials are correct.")
            raise

    def _get_db_connection(self):
        """Get a database connection"""
        return psycopg2.connect(**self.db_config)

    def store_monitoring_data(self, data: Dict) -> bool:
        """Store token monitoring data in the database
        
        Args:
            data: Dictionary containing monitoring metrics
        Returns:
            bool: Success status
        """
        try:
            with self._get_db_connection() as conn:
                cur = conn.cursor()
                
                timestamp = datetime.fromtimestamp(data['timestamp'], timezone.utc)
                
                # Store each metric type separately
                for metric_type, metric_data in data['metrics'].items():
                    cur.execute("""
                        INSERT INTO token_metrics (time, chain, token_address, metric_type, metric_value)
                        VALUES (%s, %s, %s, %s, %s)
                    """, (
                        timestamp,
                        data['chain'],
                        data['address'],
                        metric_type,
                        Json(metric_data)
                    ))
                
                conn.commit()
                return True
                
        except Exception as e:
            print(Fore.RED + f"Error storing monitoring data: {str(e)}")
            return False

    def get_historical_data(self, token_address: str, chain: str, 
                           metric_type: Optional[str] = None,
                           start_time: Optional[datetime] = None,
                           end_time: Optional[datetime] = None) -> Dict[str, Any]:
        """Retrieve historical monitoring data
        
        Args:
            token_address: Contract address
            chain: Chain name
            metric_type: Optional specific metric to retrieve
            start_time: Optional start time for data range
            end_time: Optional end time for data range
        
        Returns:
            Dict containing historical data
        """
        try:
            with self._get_db_connection() as conn:
                cur = conn.cursor()
                
                query = """
                    SELECT time, metric_type, metric_value
                    FROM token_metrics
                    WHERE token_address = %s AND chain = %s
                """
                params = [token_address, chain]
                
                if metric_type:
                    query += " AND metric_type = %s"
                    params.append(metric_type)
                
                if start_time:
                    query += " AND time >= %s"
                    params.append(start_time)
                
                if end_time:
                    query += " AND time <= %s"
                    params.append(end_time)
                
                query += " ORDER BY time DESC"
                
                cur.execute(query, params)
                rows = cur.fetchall()
                
                result = {
                    'token_address': token_address,
                    'chain': chain,
                    'data': {}
                }
                
                for row in rows:
                    timestamp, metric_type, metric_value = row
                    if metric_type not in result['data']:
                        result['data'][metric_type] = []
                    
                    result['data'][metric_type].append({
                        'timestamp': timestamp.isoformat(),
                        'value': metric_value
                    })
                
                return result
                
        except Exception as e:
            print(Fore.RED + f"Error retrieving historical data: {str(e)}")
            return None

    def _get_router_address(self, chain: str) -> str:
        """Get the DEX router address for the given chain"""
        router_addresses = {
            'Base': '0x2626664c2603336E57B271c5C0b26F421741e481',
            'Ethereum': '0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D',
            'Polygon': '0xa5E0829CaCEd8fFDD4De3c43696c57F7D7A678ff'
        }
        
        if chain not in router_addresses:
            raise ValueError(f"No router address configured for chain: {chain}")
        
        return Web3.to_checksum_address(router_addresses[chain])

    def handle_history_command(self, parts: list) -> None:
        """Handle the history command and display historical monitoring data
        
        Args:
            parts: List of command parts ['/0x', 'history', 'address', 'chain', ...]
        """
        if len(parts) < 4:
            raise ValueError("Use: /0x history <contract_address> <chain> [metric_type] [days]")
        
        try:
            address = Web3.to_checksum_address(parts[2])
        except ValueError:
            raise ValueError(f"Invalid contract address: {parts[2]}")
        
        chain = parts[3].capitalize()
        metric_type = parts[4] if len(parts) > 4 else None
        days = int(parts[5]) if len(parts) > 5 else 7
        
        # Calculate start time
        start_time = datetime.now(timezone.utc) - timedelta(days=days)
        
        data = self.get_historical_data(
            address, 
            chain,
            metric_type=metric_type,
            start_time=start_time
        )
        
        if data:
            print(Fore.CYAN + "\nHISTORICAL MONITORING DATA")
            print("═" * 50)
            print(f"Contract: {address}")
            print(f"Chain: {chain}")
            print(f"Period: Last {days} days")
            
            for metric_type, entries in data['data'].items():
                print(f"\n{metric_type.upper()}")
                print("═" * 30)
                
                # Group entries by day
                daily_entries = {}
                for entry in entries:
                    timestamp = datetime.fromisoformat(entry['timestamp'])
                    day_key = timestamp.strftime('%Y-%m-%d')
                    if day_key not in daily_entries:
                        daily_entries[day_key] = []
                    daily_entries[day_key].append(entry)
                
                if metric_type == 'reserves':
                    table_data = []
                    headers = ['Date', 'Min Reserve ($)', 'Max Reserve ($)', 'Avg Reserve ($)', 'ETH Range']
                    
                    for day, day_entries in sorted(daily_entries.items(), reverse=True):
                        token_reserves = [e['value']['token'] for e in day_entries]
                        eth_reserves = [e['value']['eth'] for e in day_entries]
                        
                        table_data.append([
                            day,
                            f"${self._format_number(min(token_reserves))}",
                            f"${self._format_number(max(token_reserves))}",
                            f"${self._format_number(sum(token_reserves)/len(token_reserves))}",
                            f"{self._format_number(min(eth_reserves))} - {self._format_number(max(eth_reserves))} ETH"
                        ])
                    print(create_table(table_data, headers=headers, tablefmt='simple'))
                    
                    # Show current values
                    latest = entries[0]
                    print(Fore.GREEN + "\nCurrent Status:")
                    print(f"Token Reserve: ${self._format_number(latest['value']['token'])}")
                    print(f"ETH Reserve: {self._format_number(latest['value']['eth'])} ETH")
                    
                elif metric_type == 'volume':
                    table_data = []
                    headers = ['Date', 'Total Volume ($)', 'Avg Volume ($)', 'Buy/Sell Ratio', 'Total Txns']
                    
                    for day, day_entries in sorted(daily_entries.items(), reverse=True):
                        volumes = [e['value']['24h'] for e in day_entries]
                        buys = sum(e['value']['txns']['buys'] for e in day_entries)
                        sells = sum(e['value']['txns']['sells'] for e in day_entries)
                        ratio = round(buys/sells, 2) if sells > 0 else 0
                        
                        table_data.append([
                            day,
                            f"${self._format_number(sum(volumes))}",
                            f"${self._format_number(sum(volumes)/len(volumes))}",
                            f"{ratio}",
                            f"{buys + sells} ({buys}/{sells})"
                        ])
                    print(create_table(table_data, headers=headers, tablefmt='simple'))
                    
                    # Show current values
                    latest = entries[0]
                    print(Fore.GREEN + "\nLast 24h Status:")
                    print(f"Volume: ${self._format_number(latest['value']['24h'])}")
                    print(f"Transactions: {latest['value']['txns']['buys']} buys, {latest['value']['txns']['sells']} sells")
                    
                elif metric_type == 'fees':
                    table_data = []
                    headers = ['Date', 'Buy Tax Range (%)', 'Sell Tax Range (%)', 'Changes']
                    
                    for day, day_entries in sorted(daily_entries.items(), reverse=True):
                        buy_taxes = [e['value']['buy_tax'] for e in day_entries]
                        sell_taxes = [e['value']['sell_tax'] for e in day_entries]
                        changes = len(set([(e['value']['buy_tax'], e['value']['sell_tax']) for e in day_entries]))
                        
                        if min(buy_taxes) == max(buy_taxes):
                            buy_range = f"{min(buy_taxes)}"
                        else:
                            buy_range = f"{min(buy_taxes)} - {max(buy_taxes)}"
                            
                        if min(sell_taxes) == max(sell_taxes):
                            sell_range = f"{min(sell_taxes)}"
                        else:
                            sell_range = f"{min(sell_taxes)} - {max(sell_taxes)}"
                        
                        table_data.append([
                            day,
                            buy_range,
                            sell_range,
                            changes - 1 if changes > 1 else "No changes"
                        ])
                    print(create_table(table_data, headers=headers, tablefmt='simple'))
                    
                    # Show current values
                    latest = entries[0]
                    print(Fore.GREEN + "\nCurrent Taxes:")
                    print(f"Buy Tax: {latest['value']['buy_tax']}%")
                    print(f"Sell Tax: {latest['value']['sell_tax']}%")
        else:
            print(Fore.YELLOW + "No historical data found")

    def monitor_live_transactions(self, token_address: str, chain: str, threshold: float) -> None:
        """Monitor live transactions above a threshold value
        
        Args:
            token_address: Contract address to monitor
            chain: Chain name
            threshold: Minimum transaction value in USD
        """
        try:
            if not self.connect_to_chain(chain):
                raise ValueError(f"Failed to connect to {chain}")
            
            token_contract = self.web3_connection.eth.contract(
                address=Web3.to_checksum_address(token_address),
                abi=TOKEN_ABI
            )
            
            # Get token decimals and initial price
            decimals = token_contract.functions.decimals().call()
            
            # Get block explorer URL from CHAIN_INFO
            explorer_url = f"{self.CHAIN_INFO[chain]['explorer_url']}/tx/"
            
            print(Fore.CYAN + "\nLIVE TRANSACTION MONITORING")
            print("═" * 50)
            print(Style.RESET_ALL + f"Contract: {token_address}")
            print(f"Chain: {chain}")
            print(f"Threshold: ${self._format_number(threshold)}")
            print(Fore.CYAN + "\nMonitoring transactions above threshold... Press any key to stop")
            print("═" * 50 + Style.RESET_ALL)

            transactions_in_window = []
            
            def format_price(price):
                """Format price with appropriate precision"""
                if price < 0.01:
                    return f"${price:.8f}"
                elif price < 1:
                    return f"${price:.4f}"
                else:
                    return f"${self._format_number(price)}"

            def handle_transfer(event):
                try:
                    # Get transaction details
                    tx_hash = event['transactionHash'].hex()
                    from_addr = event['args']['from']
                    to_addr = event['args']['to']
                    value = event['args']['value'] / (10 ** decimals)
                    
                    # Get current token price from DEXScreener
                    dex_data = self._get_dexscreener_data(token_address)
                    if dex_data and 'priceUsd' in dex_data:
                        price = float(dex_data['priceUsd'])
                        usd_value = value * price
                        
                        if usd_value >= threshold:
                            timestamp = datetime.now().strftime('%H:%M:%S')
                            tx_type = "SELL 🔴" if to_addr.lower() == self._get_router_address(chain).lower() else "BUY 🟢"
                            
                            # Print transaction data in white
                            print(Style.RESET_ALL, end='')
                            table_data = [[
                                timestamp,
                                tx_type,
                                f"${self._format_number(usd_value)}",
                                f"{self._format_number(value)}",
                                format_price(price),
                                f"{tx_hash[:6]}...{tx_hash[-4:]}"
                            ]]
                            headers = ['Time', 'Type', 'Value (USD)', 'Amount', 'Price', 'TX']
                            print(create_table(table_data, headers=headers, tablefmt='simple'))
                            
                            # Add clickable transaction link
                            print(Fore.BLUE + f"Transaction link (Ctrl+click): {explorer_url}{tx_hash}" + Style.RESET_ALL + "\n")
                            
                            # Add to transactions window
                            transactions_in_window.append({
                                'timestamp': time.time(),
                                'value': usd_value
                            })
                            
                except Exception as e:
                    print(Fore.YELLOW + f"Warning: Error processing transaction: {str(e)}" + Style.RESET_ALL)

            last_block = self.web3_connection.eth.block_number
            last_check = time.time()
            check_interval = 30
            
            while True:
                try:
                    current_block = self.web3_connection.eth.block_number
                    if current_block > last_block:
                        # Get Transfer events from new blocks
                        transfer_events = token_contract.events.Transfer().get_logs(
                            from_block=last_block + 1,
                            to_block=current_block
                        )
                        
                        for event in transfer_events:
                            handle_transfer(event)
                        
                        last_block = current_block
                    
                    # Update transactions window and show status every 30 seconds
                    current_time = time.time()
                    if current_time - last_check >= check_interval:
                        # Remove transactions older than 30 seconds
                        transactions_in_window = [
                            tx for tx in transactions_in_window 
                            if current_time - tx['timestamp'] <= check_interval
                        ]
                        
                        # Show status message
                        tx_count = len(transactions_in_window)
                        total_value = sum(tx['value'] for tx in transactions_in_window)
                        
                        if tx_count > 0:
                            print(Fore.GREEN + f"\nLast {check_interval} seconds: {tx_count} transactions above ${self._format_number(threshold)}")
                            print(f"Total value: ${self._format_number(total_value)}" + Style.RESET_ALL)
                        else:
                            print(Fore.YELLOW + f"\nNo transactions above ${self._format_number(threshold)} in the last {check_interval} seconds" + Style.RESET_ALL)
                        
                        last_check = current_time
                    
                    # Check for keyboard input
                    if msvcrt.kbhit():
                        key = msvcrt.getch()
                        print(Fore.YELLOW)
                        proceed = input("\nDo you want to stop monitoring? (y/n): ").lower()
                        print(Style.RESET_ALL, end='')
                        if proceed in ['y', 'yes']:
                            print(Fore.GREEN + "\nStopping transaction monitoring..." + Style.RESET_ALL)
                            break
                    
                    time.sleep(1)
                    
                except Exception as e:
                    print(Fore.YELLOW + f"Warning: Error checking new blocks: {str(e)}" + Style.RESET_ALL)
                    time.sleep(1)
                
        except Exception as e:
            print(Fore.RED + f"Error monitoring transactions: {str(e)}" + Style.RESET_ALL)

    def chat_with_agent(self, message: str = None) -> None:
        """Chat with the Web3 AI Agent
        
        Args:
            message: Optional initial message to the agent
        """
        try:
            self.agent_handler.start_chat(message)
        except Exception as e:
            print(Fore.RED + f"Error chatting with agent: {str(e)}" + Style.RESET_ALL)

    def handle_twitter_command(self, parts: list) -> None:
        """Handle twitter analysis command"""
        try:
            if len(parts) < 3:
                raise ValueError("Token symbol required. Use: /0x twitter <token_symbol>")
            
            token_symbol = parts[2].strip('$').upper()
            
            # Check if token exists in our list
            if token_symbol in self.TOKENS:
                print(f"\n{Fore.CYAN}Analyzing social data for {token_symbol}...{Style.RESET_ALL}")
            else:
                print(f"{Fore.YELLOW}Warning: Token {token_symbol} not in known tokens list. Proceeding with analysis anyway...{Style.RESET_ALL}")
            
            # Get and display social report
            report = self.social_handler.get_token_social_data(token_symbol)
            print(report)
            
        except Exception as e:
            print(Fore.RED + f"Error analyzing social data: {str(e)}" + Style.RESET_ALL)

    @property
    def commands_doc(self) -> dict:
        """Documentation for available commands"""
        return {
            "buy": {
                "format": "/0x buy <amount> <token> using <token> on <chain>",
                "description": "Buy tokens using another token or native currency",
                "example": "/0x buy 100 DEGEN using ETH on Base"
            },
            "sell": {
                "format": "/0x sell <amount> <token> for <token> on <chain>",
                "description": "Sell tokens for another token or native currency",
                "example": "/0x sell 100 DEGEN for ETH on Base"
            },
            "monitor": {
                "format": [
                    "/0x monitor <contract_address> <chain> [metrics]",
                    "/0x monitor live <contract_address> <chain> <threshold>"
                ],
                "description": "Monitor token metrics or live transactions",
                "example": "/0x monitor 0x4ed4e862860bed51a9570b96d89af5e1b0efefed base"
            },
            "analyze": {
                "format": "/0x analyze <contract_address> <chain>",
                "description": "Analyze contract metrics, security, and market data",
                "example": "/0x analyze 0x4ed4e862860bed51a9570b96d89af5e1b0efefed base"
            },
            "history": {
                "format": "/0x history <contract_address> <chain> [metric_type] [days]",
                "description": "View historical monitoring data",
                "example": "/0x history 0x4ed4e862860bed51a9570b96d89af5e1b0efefed base volume 30"
            },
            "send": {
                "format": "/0x send <chain> <token> <amount> to <recipient>",
                "description": "Send tokens to another address",
                "example": "/0x send Base ETH 0.1 to Ross"
            },
            "gas": {
                "format": "/0x gas <low|medium|high>",
                "description": "Set gas price strategy",
                "example": "/0x gas medium"
            },
            "new": {
                "format": ["/0x new chain", "/0x new token"],
                "description": "Add new chain or token configuration",
                "example": "/0x new chain"
            },
            "forget": {
                "format": "/0x forget chain|token <name>",
                "description": "Remove chain or token configuration",
                "example": "/0x forget token DEGEN"
            },
            "twitter": {
                "format": "/0x twitter <token_symbol>",
                "description": "Analyze social media sentiment and price correlation",
                "example": "/0x twitter $DEGEN"
            },
            "ta": {
                "description": "Technical analysis for tokens",
                "format": "/0x ta <token> <chain> [timeframe]",
                "examples": [
                    "/0x ta DEGEN Base 24h",
                    "/0x ta DEGEN Base 7d"
                ],
                "keywords": ["technical analysis", "ta", "chart"]
            }
        }

    def _load_known_users(self):
        """Load known user names and addresses from kun.py."""
        try:
            from kun import known_user_names as kun_users
            if isinstance(kun_users, dict):
                self.known_user_names = kun_users
                print(Fore.GREEN + "Known users loaded from kun.py" + Style.RESET_ALL)
            else:
                print(Fore.RED + "Error loading known users: kun.py does not contain a dictionary 'known_user_names'." + Style.RESET_ALL)
        except ImportError:
            print(Fore.RED + "Error loading known users: kun.py not found or import failed." + Style.RESET_ALL)
        except Exception as e:
            print(Fore.RED + f"Error loading known users from kun.py: {e}" + Style.RESET_ALL)

    def handle_ta_command(self, command: str) -> None:
        """Handle technical analysis commands"""
        try:
            parts = command.split()
            if len(parts) < 2:
                print("Use: /0x ta <token/address> [chain] [timeframe]")
                return
                
            # Get token/address and chain
            token = parts[0]  # Could be address or token name
            chain = parts[1].capitalize() if len(parts) > 1 else 'Base'
            timeframe = parts[2] if len(parts) > 2 else '24h'
            
            # If token is a name, get its address from TOKENS
            if not token.startswith('0x'):
                token_name = token.capitalize()
                if token_name in self.TOKENS:
                    token = self.TOKENS[token_name].get(chain, self.TOKENS[token_name].get('Base'))
                    if not token:
                        print(f"Token {token_name} not found for chain {chain}")
                        return
                else:
                    print(f"Token {token_name} not found in known tokens")
                    return
            
            # Validate chain
            if chain not in self.CHAIN_INFO:
                print(f"Chain {chain} not supported")
                return
                
            # Initialize TA handler if needed
            if not hasattr(self, 'ta_handler'):
                from web3_handler_ta import TechnicalAnalysisHandler
                self.ta_handler = TechnicalAnalysisHandler(self)
                
            # Handle async properly using asyncio.run()
            import asyncio
            asyncio.run(self.ta_handler.analyze_token(token, chain, timeframe))
                
        except Exception as e:
            print(f"Error handling TA command: {e}")

def main():
    """Main test loop for the Web3 AI Agent functionality."""
    print(Fore.LIGHTCYAN_EX + "\n" + "═" * 80)
    print(Fore.LIGHTGREEN_EX + """
    ╔═══════════════════════════════════════════╗
    ║        Web3 AI Agent Test Interface       ║
    ╚═══════════════════════════════════════════╝
    """)
    print(Fore.LIGHTCYAN_EX + "═" * 80)
    print(Fore.LIGHTYELLOW_EX + "\nAvailable commands:")
    
    print("\n/0x chat <message>")
    print("    - Chat with AI agent for natural language interactions")

    print("\nTx Commands:")
    print("\n  /0x buy <amount> <token> using <token> on <chain>")
    print("  /0x sell <amount> <token> for <token> on <chain>")
    print("  /0x send <chain> <token> <amount> to <recipient>")
    print("  /0x gas <low|medium|high>")
    print("  /0x receive")
    
    print("\nAnalysis commands:")
    print("\n  /0x analyze <contract_address> <chain>")
    print("    - Analyzes contract metrics, security, and market data")
    print("    - Currently supported chains: Base")
    print("    - Example: /0x analyze 0x4ed4e862860bed51a9570b96d89af5e1b0efefed base")
    
    print("\n  /0x ta <token> <chain> [timeframe]")
    print("    - Performs technical analysis on token")
    print("    - Timeframe options: 1h, 4h, 12h, 24h, 7d, 30d (default: 24h)")
    print("    - Example: /0x ta DEGEN Base")
    print("    - Example: /0x ta DEGEN Base 7d")
    
    print("\nMonitoring commands:")
    print("\n  /0x monitor <contract_address> <chain> [metrics]")
    print("    - Monitors token metrics in real-time")
    print("    - Optional metrics: reserves, volume, fees (default: all)")
    print("    - Example: /0x monitor 0x4ed4e862860bed51a9570b96d89af5e1b0efefed base")
    print("    - Example: /0x monitor 0x4ed4e862860bed51a9570b96d89af5e1b0efefed base reserves,volume")

    print("\n  /0x monitor live <contract_address> <chain> <threshold>")
    print("    - Monitors live transactions above threshold value")
    print("    - Threshold in USD (e.g., 50000 for $50k)")
    print("    - Example: /0x monitor live 0x4ed4e862860bed51a9570b96d89af5e1b0efefed base 50000")

    print("\n  /0x history <contract_address> <chain> [metric_type] [days]")
    print("    - Shows historical monitoring data")
    print("    - Optional metric_type: reserves, volume, fees (default: all)")
    print("    - Optional days: number of days to look back (default: 7)")
    print("    - Example: /0x history 0x4ed4e862860bed51a9570b96d89af5e1b0efefed base")
    print("    - Example: /0x history 0x4ed4e862860bed51a9570b96d89af5e1b0efefed base volume 30")
    
    print("\nSocial commands:")
    print("\n  /0x twitter <token_symbol>")
    print("    - Analyzes social media sentiment and price correlation")
    print("    - Example: /0x twitter $DEGEN")
    print("    - Example: /0x twitter USDC")

    print("\nConfiguration commands:")
    print("\n  /0x new chain")
    print("  /0x new token")
    print("  /0x forget chain <name>")
    print("  /0x forget token <name>")

    print(Fore.LIGHTCYAN_EX + "═" * 80)

    test_users = {
        'Ross': {
            'full_name': 'Ross Peili',
            'call_name': 'Ross',
            'public0x': '0x14b16Ab34fB80f7Bdfd694394600898416a1821c'
        }
    }
    
    handler = Web3Handler()
    
    while True:
        try:
            command = input(f"\n{Fore.GREEN}Enter command: {Style.RESET_ALL}")
            
            if command.lower() in ['exit', 'quit', 'q']:
                print(f"{Fore.LIGHTGREEN_EX}[SYSTEM] Exiting Web3 Transaction Interface...{Style.RESET_ALL}")
                break
                
            if not command.strip():
                continue
            
            if command.startswith('/0x'):
                handler.handle_0x_command(command, False, False, None)
            else:
                print(Fore.RED + "Invalid command. Use /0x followed by: chat, buy, sell, send, gas, receive, analyze, ta, monitor, or twitter")

        except KeyboardInterrupt:
            print(f"\n{Fore.LIGHTGREEN_EX}[SYSTEM] Exiting Web3 Transaction Interface...{Style.RESET_ALL}")
            break
        except Exception as e:
            print(f"{Fore.RED}[ERROR] {str(e)}{Style.RESET_ALL}")

if __name__ == "__main__":
    main()
