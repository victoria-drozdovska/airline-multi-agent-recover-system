"""
Agent Communication Module for Multi-Agent AI Recovery System

This module provides a robust communication framework for inter-agent
messaging using asyncio queues and standardized message formats.


"""

import asyncio
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Callable, List
from enum import Enum
from dataclasses import dataclass, asdict
import logging
import structlog

logger = structlog.get_logger(__name__)

class MessageType(Enum):
    """Types of messages that can be sent between agents."""
    TASK_REQUEST = "task_request"
    TASK_RESPONSE = "task_response"
    STATUS_UPDATE = "status_update"
    ERROR_NOTIFICATION = "error_notification"
    HEARTBEAT = "heartbeat"
    SHUTDOWN = "shutdown"

class MessagePriority(Enum):
    """Priority levels for message processing."""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4

@dataclass
class AgentMessage:
    """Standardized message format for inter-agent communication."""
    message_id: str
    message_type: MessageType
    sender_id: str
    recipient_id: str
    payload: Dict[str, Any]
    priority: MessagePriority = MessagePriority.NORMAL
    timestamp: datetime = None
    correlation_id: Optional[str] = None
    timeout_seconds: int = 60
    retry_count: int = 0
    max_retries: int = 3

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()

    def to_dict(self) -> Dict[str, Any]:
        """Convert message to dictionary for serialization."""
        data = asdict(self)
        data['message_type'] = self.message_type.value
        data['priority'] = self.priority.value
        data['timestamp'] = self.timestamp.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AgentMessage':
        """Create message from dictionary."""
        data['message_type'] = MessageType(data['message_type'])
        data['priority'] = MessagePriority(data['priority'])
        data['timestamp'] = datetime.fromisoformat(data['timestamp'])
        return cls(**data)

class CircuitBreakerState(Enum):
    """States for the circuit breaker pattern."""
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

class CircuitBreaker:
    """Circuit breaker implementation for agent communication."""
    
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = CircuitBreakerState.CLOSED

    async def call(self, func: Callable, *args, **kwargs):
        """Execute function with circuit breaker protection."""
        if self.state == CircuitBreakerState.OPEN:
            if self._should_attempt_reset():
                self.state = CircuitBreakerState.HALF_OPEN
            else:
                raise Exception("Circuit breaker is OPEN")

        try:
            result = await func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise e

    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset."""
        if self.last_failure_time is None:
            return True
        return datetime.now() - self.last_failure_time > timedelta(seconds=self.recovery_timeout)

    def _on_success(self):
        """Handle successful call."""
        self.failure_count = 0
        self.state = CircuitBreakerState.CLOSED

    def _on_failure(self):
        """Handle failed call."""
        self.failure_count += 1
        self.last_failure_time = datetime.now()
        
        if self.failure_count >= self.failure_threshold:
            self.state = CircuitBreakerState.OPEN

class RetryPolicy:
    """Retry policy with exponential backoff."""
    
    def __init__(self, max_retries: int = 3, base_delay: float = 1.0, max_delay: float = 60.0):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay

    async def execute(self, func: Callable, *args, **kwargs):
        """Execute function with retry policy."""
        last_exception = None
        
        for attempt in range(self.max_retries + 1):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                last_exception = e
                
                if attempt < self.max_retries:
                    delay = min(self.base_delay * (2 ** attempt), self.max_delay)
                    logger.warning(
                        "Function call failed, retrying",
                        attempt=attempt + 1,
                        max_retries=self.max_retries,
                        delay=delay,
                        error=str(e)
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(
                        "Function call failed after all retries",
                        attempts=attempt + 1,
                        error=str(e)
                    )
        
        raise last_exception

class AgentCommunicationHub:
    """Central communication hub for managing agent message routing."""
    
    def __init__(self):
        self.agents: Dict[str, 'AgentEndpoint'] = {}
        self.message_queues: Dict[str, asyncio.Queue] = {}
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.retry_policies: Dict[str, RetryPolicy] = {}
        self.running = False
        self.message_history: List[AgentMessage] = []
        self.max_history_size = 1000

    async def register_agent(self, agent_id: str, agent_endpoint: 'AgentEndpoint'):
        """Register an agent with the communication hub."""
        self.agents[agent_id] = agent_endpoint
        self.message_queues[agent_id] = asyncio.Queue()
        self.circuit_breakers[agent_id] = CircuitBreaker()
        self.retry_policies[agent_id] = RetryPolicy()
        
        logger.info("Agent registered", agent_id=agent_id)

    async def unregister_agent(self, agent_id: str):
        """Unregister an agent from the communication hub."""
        if agent_id in self.agents:
            del self.agents[agent_id]
            del self.message_queues[agent_id]
            del self.circuit_breakers[agent_id]
            del self.retry_policies[agent_id]
            
            logger.info("Agent unregistered", agent_id=agent_id)

    async def send_message(self, message: AgentMessage) -> bool:
        """Send a message to the specified recipient."""
        if message.recipient_id not in self.message_queues:
            logger.error("Recipient not found", recipient=message.recipient_id)
            return False

        try:
            # Add to message history
            self._add_to_history(message)
            
            # Put message in recipient's queue
            await self.message_queues[message.recipient_id].put(message)
            
            logger.debug(
                "Message sent",
                message_id=message.message_id,
                sender=message.sender_id,
                recipient=message.recipient_id,
                type=message.message_type.value
            )
            
            return True
            
        except Exception as e:
            logger.error(
                "Failed to send message",
                message_id=message.message_id,
                error=str(e)
            )
            return False

    async def send_request_with_response(self, message: AgentMessage, timeout: int = 60) -> Optional[AgentMessage]:
        """Send a request message and wait for a response."""
        correlation_id = str(uuid.uuid4())
        message.correlation_id = correlation_id
        
        # Create a queue for the response
        response_queue = asyncio.Queue()
        response_key = f"{message.recipient_id}_{correlation_id}"
        
        # Store the response queue temporarily
        self.message_queues[response_key] = response_queue
        
        try:
            # Send the request
            success = await self.send_message(message)
            if not success:
                return None
            
            # Wait for response with timeout
            try:
                response = await asyncio.wait_for(response_queue.get(), timeout=timeout)
                return response
            except asyncio.TimeoutError:
                logger.warning(
                    "Request timeout",
                    message_id=message.message_id,
                    timeout=timeout
                )
                return None
                
        finally:
            # Cleanup response queue
            if response_key in self.message_queues:
                del self.message_queues[response_key]

    async def get_messages(self, agent_id: str) -> List[AgentMessage]:
        """Get all pending messages for an agent."""
        if agent_id not in self.message_queues:
            return []
        
        messages = []
        queue = self.message_queues[agent_id]
        
        while not queue.empty():
            try:
                message = queue.get_nowait()
                messages.append(message)
            except asyncio.QueueEmpty:
                break
        
        return messages

    def _add_to_history(self, message: AgentMessage):
        """Add message to history with size limit."""
        self.message_history.append(message)
        
        if len(self.message_history) > self.max_history_size:
            self.message_history = self.message_history[-self.max_history_size:]

    async def get_agent_status(self) -> Dict[str, Any]:
        """Get status of all registered agents."""
        status = {
            'total_agents': len(self.agents),
            'registered_agents': list(self.agents.keys()),
            'message_queues': {
                agent_id: queue.qsize() 
                for agent_id, queue in self.message_queues.items()
                if not agent_id.endswith('_')  # Exclude temporary response queues
            },
            'circuit_breaker_states': {
                agent_id: breaker.state.value
                for agent_id, breaker in self.circuit_breakers.items()
            },
            'message_history_size': len(self.message_history)
        }
        
        return status

class AgentEndpoint:
    """Base class for agent endpoints that can send and receive messages."""
    
    def __init__(self, agent_id: str, communication_hub: AgentCommunicationHub):
        self.agent_id = agent_id
        self.communication_hub = communication_hub
        self.running = False
        self.message_handlers: Dict[MessageType, Callable] = {}

    async def start(self):
        """Start the agent endpoint."""
        await self.communication_hub.register_agent(self.agent_id, self)
        self.running = True
        
        # Start message processing loop
        asyncio.create_task(self._message_processing_loop())
        
        logger.info("Agent endpoint started", agent_id=self.agent_id)

    async def stop(self):
        """Stop the agent endpoint."""
        self.running = False
        await self.communication_hub.unregister_agent(self.agent_id)
        
        logger.info("Agent endpoint stopped", agent_id=self.agent_id)

    def register_handler(self, message_type: MessageType, handler: Callable):
        """Register a handler for a specific message type."""
        self.message_handlers[message_type] = handler

    async def send_message(self, recipient_id: str, message_type: MessageType, 
                          payload: Dict[str, Any], priority: MessagePriority = MessagePriority.NORMAL) -> bool:
        """Send a message to another agent."""
        message = AgentMessage(
            message_id=str(uuid.uuid4()),
            message_type=message_type,
            sender_id=self.agent_id,
            recipient_id=recipient_id,
            payload=payload,
            priority=priority
        )
        
        return await self.communication_hub.send_message(message)

    async def send_request(self, recipient_id: str, payload: Dict[str, Any], 
                          timeout: int = 60) -> Optional[AgentMessage]:
        """Send a request and wait for a response."""
        message = AgentMessage(
            message_id=str(uuid.uuid4()),
            message_type=MessageType.TASK_REQUEST,
            sender_id=self.agent_id,
            recipient_id=recipient_id,
            payload=payload,
            timeout_seconds=timeout
        )
        
        return await self.communication_hub.send_request_with_response(message, timeout)

    async def send_response(self, original_message: AgentMessage, response_payload: Dict[str, Any]):
        """Send a response to a received message."""
        response_message = AgentMessage(
            message_id=str(uuid.uuid4()),
            message_type=MessageType.TASK_RESPONSE,
            sender_id=self.agent_id,
            recipient_id=original_message.sender_id,
            payload=response_payload,
            correlation_id=original_message.correlation_id
        )
        
        # If this is a response to a request, send to the response queue
        if original_message.correlation_id:
            response_key = f"{self.agent_id}_{original_message.correlation_id}"
            if response_key in self.communication_hub.message_queues:
                await self.communication_hub.message_queues[response_key].put(response_message)
                return
        
        # Otherwise, send normally
        await self.communication_hub.send_message(response_message)

    async def _message_processing_loop(self):
        """Main message processing loop."""
        while self.running:
            try:
                messages = await self.communication_hub.get_messages(self.agent_id)
                
                for message in messages:
                    await self._process_message(message)
                
                # Small delay to prevent busy waiting
                await asyncio.sleep(0.1)
                
            except Exception as e:
                logger.error("Error in message processing loop", agent_id=self.agent_id, error=str(e))
                await asyncio.sleep(1)

    async def _process_message(self, message: AgentMessage):
        """Process a received message."""
        try:
            handler = self.message_handlers.get(message.message_type)
            
            if handler:
                await handler(message)
            else:
                logger.warning(
                    "No handler for message type",
                    agent_id=self.agent_id,
                    message_type=message.message_type.value
                )
                
        except Exception as e:
            logger.error(
                "Error processing message",
                agent_id=self.agent_id,
                message_id=message.message_id,
                error=str(e)
            )

# Global communication hub instance
communication_hub = AgentCommunicationHub()

# Utility functions for easy access
async def create_agent_endpoint(agent_id: str) -> AgentEndpoint:
    """Create and start a new agent endpoint."""
    endpoint = AgentEndpoint(agent_id, communication_hub)
    await endpoint.start()
    return endpoint

async def send_agent_message(sender_id: str, recipient_id: str, message_type: MessageType, 
                           payload: Dict[str, Any]) -> bool:
    """Send a message between agents."""
    message = AgentMessage(
        message_id=str(uuid.uuid4()),
        message_type=message_type,
        sender_id=sender_id,
        recipient_id=recipient_id,
        payload=payload
    )
    
    return await communication_hub.send_message(message)

async def get_communication_status() -> Dict[str, Any]:
    """Get the current status of the communication hub."""
    return await communication_hub.get_agent_status()
