"""
Genetic algorithm optimization for trading strategies.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Tuple, Callable
from datetime import datetime
import random
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing

from config.logging import get_logger
from backtesting.backtest_engine import BacktestEngine

logger = get_logger(__name__)


class Individual:
    """Individual in genetic algorithm population."""
    
    def __init__(self, parameters: Dict[str, Any]):
        """
        Initialize individual.
        
        Args:
            parameters: Strategy parameters
        """
        self.parameters = parameters
        self.fitness: Optional[float] = None
        self.backtest_results: Optional[Dict[str, Any]] = None
    
    def __str__(self):
        return f"Individual(fitness={self.fitness}, params={self.parameters})"


class GeneticOptimizer:
    """Genetic algorithm optimizer for trading strategies."""
    
    def __init__(
        self,
        population_size: int = 50,
        generations: int = 20,
        mutation_rate: float = 0.1,
        crossover_rate: float = 0.8,
        elite_size: int = 5
    ):
        """
        Initialize genetic optimizer.
        
        Args:
            population_size: Size of population
            generations: Number of generations
            mutation_rate: Mutation probability
            crossover_rate: Crossover probability
            elite_size: Number of elite individuals to preserve
        """
        self.population_size = population_size
        self.generations = generations
        self.mutation_rate = mutation_rate
        self.crossover_rate = crossover_rate
        self.elite_size = elite_size
        
        self.population: List[Individual] = []
        self.best_individual: Optional[Individual] = None
        self.fitness_history: List[float] = []
        
        logger.info(f"Initialized GeneticOptimizer with {population_size} individuals, {generations} generations")
    
    def create_individual(self, param_bounds: Dict[str, Tuple[Any, Any]]) -> Individual:
        """
        Create a random individual.
        
        Args:
            param_bounds: Parameter bounds for each parameter
            
        Returns:
            Random individual
        """
        parameters = {}
        
        for param_name, (min_val, max_val) in param_bounds.items():
            if isinstance(min_val, int) and isinstance(max_val, int):
                # Integer parameter
                parameters[param_name] = random.randint(min_val, max_val)
            elif isinstance(min_val, float) or isinstance(max_val, float):
                # Float parameter
                parameters[param_name] = random.uniform(float(min_val), float(max_val))
            else:
                # Discrete parameter (list of choices)
                if isinstance(min_val, (list, tuple)):
                    parameters[param_name] = random.choice(min_val)
                else:
                    parameters[param_name] = min_val
        
        return Individual(parameters)
    
    def initialize_population(self, param_bounds: Dict[str, Tuple[Any, Any]]) -> None:
        """
        Initialize random population.
        
        Args:
            param_bounds: Parameter bounds for each parameter
        """
        self.population = []
        for _ in range(self.population_size):
            individual = self.create_individual(param_bounds)
            self.population.append(individual)
        
        logger.info(f"Initialized population with {len(self.population)} individuals")
    
    def evaluate_fitness(
        self,
        strategy_class: Any,
        data: pd.DataFrame,
        fitness_metric: str = 'sharpe_ratio',
        initial_cash: float = 100000.0
    ) -> None:
        """
        Evaluate fitness for all individuals in population.
        
        Args:
            strategy_class: Strategy class to optimize
            data: Market data for backtesting
            fitness_metric: Metric to optimize
            initial_cash: Initial cash for backtesting
        """
        logger.info("Evaluating fitness for population")
        
        # Evaluate fitness for each individual
        for individual in self.population:
            if individual.fitness is None:  # Only evaluate if not already done
                try:
                    # Run backtest
                    engine = BacktestEngine(initial_cash=initial_cash)
                    engine.add_strategy(strategy_class, **individual.parameters)
                    engine.add_data_from_dataframe(data, 'GENETIC_OPT')
                    
                    results = engine.run()
                    individual.backtest_results = results
                    individual.fitness = results.get(fitness_metric, -np.inf)
                    
                except Exception as e:
                    logger.error(f"Error evaluating individual {individual.parameters}: {e}")
                    individual.fitness = -np.inf
        
        # Sort population by fitness (descending)
        self.population.sort(key=lambda x: x.fitness if x.fitness is not None else -np.inf, reverse=True)
        
        # Update best individual
        if self.population[0].fitness is not None:
            if self.best_individual is None or self.population[0].fitness > self.best_individual.fitness:
                self.best_individual = self.population[0]
        
        # Record fitness history
        best_fitness = self.population[0].fitness if self.population[0].fitness is not None else -np.inf
        self.fitness_history.append(best_fitness)
        
        logger.info(f"Best fitness: {best_fitness:.4f}")
    
    def selection(self) -> List[Individual]:
        """
        Select parents for reproduction using tournament selection.
        
        Returns:
            Selected parents
        """
        parents = []
        tournament_size = 3
        
        for _ in range(self.population_size - self.elite_size):
            # Tournament selection
            tournament = random.sample(self.population, min(tournament_size, len(self.population)))
            winner = max(tournament, key=lambda x: x.fitness if x.fitness is not None else -np.inf)
            parents.append(winner)
        
        return parents
    
    def crossover(
        self,
        parent1: Individual,
        parent2: Individual,
        param_bounds: Dict[str, Tuple[Any, Any]]
    ) -> Tuple[Individual, Individual]:
        """
        Create offspring through crossover.
        
        Args:
            parent1: First parent
            parent2: Second parent
            param_bounds: Parameter bounds
            
        Returns:
            Two offspring individuals
        """
        if random.random() > self.crossover_rate:
            # No crossover, return copies of parents
            return Individual(parent1.parameters.copy()), Individual(parent2.parameters.copy())
        
        # Single-point crossover
        param_names = list(parent1.parameters.keys())
        crossover_point = random.randint(1, len(param_names) - 1)
        
        child1_params = {}
        child2_params = {}
        
        for i, param_name in enumerate(param_names):
            if i < crossover_point:
                child1_params[param_name] = parent1.parameters[param_name]
                child2_params[param_name] = parent2.parameters[param_name]
            else:
                child1_params[param_name] = parent2.parameters[param_name]
                child2_params[param_name] = parent1.parameters[param_name]
        
        return Individual(child1_params), Individual(child2_params)
    
    def mutate(self, individual: Individual, param_bounds: Dict[str, Tuple[Any, Any]]) -> None:
        """
        Mutate an individual.
        
        Args:
            individual: Individual to mutate
            param_bounds: Parameter bounds
        """
        for param_name, (min_val, max_val) in param_bounds.items():
            if random.random() < self.mutation_rate:
                if isinstance(min_val, int) and isinstance(max_val, int):
                    # Integer parameter
                    individual.parameters[param_name] = random.randint(min_val, max_val)
                elif isinstance(min_val, float) or isinstance(max_val, float):
                    # Float parameter - Gaussian mutation
                    current_val = individual.parameters[param_name]
                    mutation_strength = (max_val - min_val) * 0.1  # 10% of range
                    new_val = current_val + random.gauss(0, mutation_strength)
                    new_val = max(min_val, min(max_val, new_val))  # Clamp to bounds
                    individual.parameters[param_name] = new_val
                else:
                    # Discrete parameter
                    if isinstance(min_val, (list, tuple)):
                        individual.parameters[param_name] = random.choice(min_val)
    
    def optimize(
        self,
        strategy_class: Any,
        data: pd.DataFrame,
        param_bounds: Dict[str, Tuple[Any, Any]],
        fitness_metric: str = 'sharpe_ratio',
        initial_cash: float = 100000.0
    ) -> Dict[str, Any]:
        """
        Run genetic algorithm optimization.
        
        Args:
            strategy_class: Strategy class to optimize
            data: Market data for backtesting
            param_bounds: Parameter bounds for optimization
            fitness_metric: Metric to optimize
            initial_cash: Initial cash for backtesting
            
        Returns:
            Optimization results
        """
        logger.info(f"Starting genetic algorithm optimization for {strategy_class.__name__}")
        
        # Initialize population
        self.initialize_population(param_bounds)
        
        # Evolution loop
        for generation in range(self.generations):
            logger.info(f"Generation {generation + 1}/{self.generations}")
            
            # Evaluate fitness
            self.evaluate_fitness(strategy_class, data, fitness_metric, initial_cash)
            
            # Create next generation
            if generation < self.generations - 1:  # Don't create new generation on last iteration
                # Keep elite individuals
                new_population = self.population[:self.elite_size].copy()
                
                # Select parents
                parents = self.selection()
                
                # Create offspring
                while len(new_population) < self.population_size:
                    parent1, parent2 = random.sample(parents, 2)
                    child1, child2 = self.crossover(parent1, parent2, param_bounds)
                    
                    # Mutate children
                    self.mutate(child1, param_bounds)
                    self.mutate(child2, param_bounds)
                    
                    new_population.extend([child1, child2])
                
                # Trim to population size
                self.population = new_population[:self.population_size]
            
            # Log progress
            best_fitness = self.population[0].fitness if self.population[0].fitness is not None else -np.inf
            avg_fitness = np.mean([ind.fitness for ind in self.population if ind.fitness is not None])
            logger.info(f"Generation {generation + 1}: Best={best_fitness:.4f}, Avg={avg_fitness:.4f}")
        
        # Final evaluation
        self.evaluate_fitness(strategy_class, data, fitness_metric, initial_cash)
        
        # Prepare results
        results = {
            'best_individual': self.best_individual,
            'best_parameters': self.best_individual.parameters if self.best_individual else {},
            'best_fitness': self.best_individual.fitness if self.best_individual else -np.inf,
            'fitness_metric': fitness_metric,
            'generations': self.generations,
            'population_size': self.population_size,
            'fitness_history': self.fitness_history,
            'final_population': self.population
        }
        
        logger.info(f"Genetic optimization completed. Best {fitness_metric}: {results['best_fitness']:.4f}")
        return results
    
    def get_optimization_summary(self) -> Dict[str, Any]:
        """Get optimization summary statistics."""
        if not self.fitness_history:
            return {'error': 'No optimization run yet'}
        
        return {
            'initial_fitness': self.fitness_history[0],
            'final_fitness': self.fitness_history[-1],
            'improvement': self.fitness_history[-1] - self.fitness_history[0],
            'best_generation': np.argmax(self.fitness_history) + 1,
            'convergence_rate': len([i for i in range(1, len(self.fitness_history)) 
                                   if self.fitness_history[i] > self.fitness_history[i-1]]) / len(self.fitness_history)
        }
