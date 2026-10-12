from pydantic import BaseModel


class MissDistance(BaseModel):
    kilometers: float
    astronomical: float
    lunar: float
    
class RelativeVelocity(BaseModel):
    kilometers_per_hour: float
    kilometers_per_second: float
    miles_per_hour: float

class CloseApproach(BaseModel):
    close_approach_date: str
    close_approach_date_full: str
    epoch_date_close_approach: int
    miss_distance: MissDistance
    relative_velocity: RelativeVelocity
    orbiting_body: str

class DiameterRange(BaseModel):
    estimated_diameter_min: float
    estimated_diameter_max: float
    
class Asteroid(BaseModel):
    id: str
    name: str
    absolute_magnitude_h: float
    is_potentially_hazardous_asteroid: bool
    is_sentry_object: bool
    estimated_diameter: DiameterRange
    close_approach_data: list[CloseApproach]

def asteroid_from_nasa(data: dict) -> Asteroid:
    diameter = data["estimated_diameter"]["meters"]

    return Asteroid(
        id=data["id"],
        name=data["name"],
        absolute_magnitude_h=data["absolute_magnitude_h"],
        is_potentially_hazardous_asteroid=data["is_potentially_hazardous_asteroid"],
        is_sentry_object=data["is_sentry_object"],
        estimated_diameter=DiameterRange(
            estimated_diameter_min=diameter["estimated_diameter_min"],
            estimated_diameter_max=diameter["estimated_diameter_max"],
        ),
        close_approach_data=[
            CloseApproach.model_validate(approach)
            for approach in data["close_approach_data"]
        ],
    )    


