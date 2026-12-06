use crate::data_model::graphs::VertexId;

#[derive(Debug, Clone)]
pub struct ResultSPSP {
    pub distance: i64,
    pub path: Vec<VertexId>,
}

#[derive(Debug, Clone)]
pub struct ResultSSSP {
    pub distances: Vec<Option<i64>>,
    pub predecessors: Vec<Option<VertexId>>,
}

#[derive(Debug, Clone)]
pub struct ResultAPSP {
    pub distances: Vec<Vec<Option<i64>>>,
    pub predecessors: Vec<Vec<Option<VertexId>>>,
}
